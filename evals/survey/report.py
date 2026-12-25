"""Local survey outputs. Never embed answers, tool arguments or full workspaces."""

import csv
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from .metrics import analyze


def number(x, fmt=",.1f", unit=""):
    return "—" if x is None else format(x, fmt) + unit


def money(x):
    return "—" if x is None else f"${x:,.5f}"


def percent(x):
    return number(x, ".1%")


def points(x):
    return number(None if x is None else 100 * x, "+.1f", " pp")


def markdown(data):
    info, k = data["study"], data["study"]["repeats"]
    view = data["views"]["All cases"]
    lines = [
        "# Harness survey",
        "",
        "**Live study**" if info["live"] else
        "**Offline calibration. Simulated answers only. No model calls or measured performance.**",
        "",
        f"Client `{info['client']}` · {k} repetitions · seed {info['seed']} · "
        f"{data['attempts']}/{data['planned']} attempted · {data['unscored']} unscored · "
        f"{data['missing']} missing or skipped.",
    ]
    if info["live"]:
        prices = data["prices"]
        lines += ["", f"Reported model `{info['reported_model'] or 'unknown'}` · "
                  f"known spend {money(data['known_spend'])} across all attempts "
                  f"({prices.get('client', 0)} client estimates, {prices.get('estimated', 0)} "
                  f"rate estimates, {prices.get('unknown', 0)} unknown). Actual billing may differ."]
    else:
        lines += ["", "The same reference answer is used for every prompt and profile within a case and round. "
                  f"The graders produced {len(data['calibration_mismatches'])} unexpected outcomes."]
    if info["skipped"]:
        lines += ["", *[f"- Excluded `{name}` — {why}" for name, why in info["skipped"].items()]]
    lines += [
        "",
        "## Behavioral cases",
        "",
        f"| Condition | Complete cases | Passes | Rate | pass@{k} | pass^{k} | Boundary failures | "
        "Median tokens | Median seconds | Median USD | USD per pass |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for label, a in view["arms"].items():
        lines.append(f"| {label} | {a['complete']}/{a['cases']} | {a['successes']}/{a['n']} | "
                     f"{percent(a['rate'])} | {percent(a['any'])} | {percent(a['all'])} | "
                     f"{a['boundary_failures']} | {number(a['tokens'])} | {number(a['seconds'])} | "
                     f"{money(a['cost'])} | {money(a['cost_per_pass'])} |")
    lines += [
        "",
        f"pass@{k} requires at least one success per case. pass^{k} requires success every time. "
        "Only complete cases contribute to rates and medians. Boundary failures cover all attempts. "
        "USD per pass includes failed scored attempts and requires complete prices.",
        "",
        "## Matched comparisons",
        "",
        "| Reference → comparison | Cases | Δ rate | Δ always pass | Wins / losses / ties | "
        "Δ tokens | Δ seconds | Δ USD | Δ USD per pass |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for p in view["pairs"]:
        lines.append(f"| {p['left']} → {p['right']} | {p['matched']}/{p['eligible']} | "
                     f"{points(p['delta'])} | {points(p['all']['delta'])} | {p['wins']} / {p['losses']} / {p['ties']} | "
                     f"{number(p['tokens']['delta'], '+,.1f')} | {number(p['seconds']['delta'], '+.1f')} | "
                     f"{number(p['cost']['delta'], '+.5f')} | {number(p['cost_per_pass']['delta'], '+.5f')} |")
    lines += [
        "",
        "Each row includes only cases with all repetitions scored on both sides. Usage deltas are "
        "medians of paired differences where both readings are known. The last column compares "
        "each side’s cost per pass using just these matched cases. Positive resource changes mean the "
        "comparison used more. A dash means unavailable. See [the interactive report](report.html) "
        "for case breakdowns, metric coverage and prompts.",
    ]
    if data.get("checks"):
        lines += ["", "## Checks by column", "",
                  "Passes over scored samples for each check, by profile. *Format* marks a check that "
                  "reads a fixed line or heading only the skill defines; the other checks read behaviour."]
        for suite, rows in data["checks"].items():
            profiles = list(rows[0]["columns"])
            lines += ["", f"### {suite}", "", "| Check | Kind | " + " | ".join(profiles) + " |",
                      "|---|---|" + "---:|" * len(profiles)]
            for row in rows:
                cells = [dash_cell(row["columns"].get(p)) for p in profiles]
                lines.append(f"| {row['check']} | {'format' if row['format'] else 'behaviour'} | "
                             + " | ".join(cells) + " |")
    if d := data["discovery"]:
        lines += [
            "",
            "## Catalog discovery",
            "",
            f"False activation on ordinary prompts {percent(d['null_false_positive_rate'])} · "
            f"on implicit requests for opt-in skills {percent(d['opt_in_false_positive_rate'])} · "
            f"{d['unscored']} unscored.",
            "",
            "| Skill | Precision | Recall |", "|---|---:|---:|",
            *[f"| {skill} | {percent(v['precision'])} | {percent(v['recall'])} |"
              for skill, v in d["skills"].items()],
        ]
    return "\n".join(lines) + "\n"


def dash_cell(cell):
    return "—" if not cell else f"{cell[0]}/{cell[1]}"


def csv_value(value):
    if isinstance(value, list):
        value = ", ".join(value)
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def write_reports(directory, plan, raw, meta):
    data = analyze(plan, raw)
    models = {r["model"] for r in data["rows"] if r["status"] in ("pass", "fail") and r["model"]}
    data["study"] = {**{k: v for k, v in plan.items() if k != "sequence"}, **meta,
                     "reported_model": next(iter(models), None) if plan["live"] else None}
    payload = json.dumps(data, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    safe = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    html = Path(__file__).with_name("report.html").read_text().replace("{{SURVEY_DATA}}", safe)
    files = {"summary.json": payload + "\n", "report.html": html, "report.md": markdown(data), "trials.csv": None}
    for name, contents in files.items():
        # Replace only the four derived files. Never follow a pre-existing symlink.
        with NamedTemporaryFile("w", encoding="utf-8", newline="", dir=directory, delete=False) as f:
            if contents is None:
                writer = csv.DictWriter(f, fieldnames=data["rows"][0])
                writer.writeheader()
                for row in data["rows"]:
                    writer.writerow({k: csv_value(v) for k, v in row.items()})
            else:
                f.write(contents)
        Path(f.name).replace(directory / name)
    return data
