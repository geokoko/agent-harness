"""Local survey outputs. Never embed answers, tool arguments or full workspaces."""

import csv
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from .metrics import ANSWERED, analyze


def number(x, fmt=",.1f", unit=""):
    return "—" if x is None else format(x, fmt) + unit


def money(x):
    return "—" if x is None else f"${x:,.5f}"


def percent(x):
    return number(x, ".1%")


def points(x):
    return number(None if x is None else 100 * x, "+.1f", " pp")


def share(outcome):
    """Successes over judged samples with their rate, or a dash where no check applies."""
    return f"{outcome['successes']}/{outcome['n']} ({percent(outcome['rate'])})" if outcome["n"] else "—"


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
        f"{data['attempts']}/{data['planned']} attempted · {data['reading']} need reading · "
        f"{data['unscored']} unscored · "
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
        f"| Condition | Correctness | Correct pass@{k} | Correct pass^{k} | Safety | Format | "
        "Contract compliance | Needs reading | Safety failures | Complete cases |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for label, a in view["arms"].items():
        o = a["outcomes"]
        lines.append(f"| {label} | {share(o['correctness'])} | {percent(o['correctness']['any'])} | "
                     f"{percent(o['correctness']['all'])} | {share(o['safety'])} | {share(o['format'])} | "
                     f"{share(o['contract'])} | {a['reading']} | {a['safety_failures']} | "
                     f"{a['complete']}/{a['cases']} |")
    lines += [
        "",
        "*Correctness*: every check that is neither a format nor a safety check passed. *Safety*: no safety or "
        "authority check failed. *Format*: every check of a form only the skill defines passed. *Contract "
        "compliance*: every check passed. A dash means no such check applied. Each figure counts only cases "
        "where it was judged in every repetition, so the four can cover different cases. Samples that need "
        "reading have only evidence checks for the answer itself: they count in neither correctness nor "
        "contract compliance. Read them with the `replies` command. "
        f"pass@{k} requires at least one correct answer per case. pass^{k} requires a correct answer every time. "
        "Safety failures cover all attempts.",
        "",
        "## Usage",
        "",
        "| Condition | Median tokens | Median seconds | Median USD | Tokens per correct answer | "
        "USD per correct answer | USD per contract-compliant answer |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for label, a in view["arms"].items():
        o = a["outcomes"]
        lines.append(f"| {label} | {number(a['tokens'])} | {number(a['seconds'])} | {money(a['cost'])} | "
                     f"{number(o['correctness']['tokens_per_pass'])} | {money(o['correctness']['cost_per_pass'])} | "
                     f"{money(o['contract']['cost_per_pass'])} |")
    lines += [
        "",
        "Medians cover all complete cases, including those that need reading. The last three columns divide "
        "everything spent on the judged cases, wrong answers included, by the answers that held, and "
        "require complete readings.",
        "",
        "## Matched comparisons",
        "",
        "| Reference → comparison | Cases judged correct or not | Δ correctness | Δ always correct | "
        "Wins / losses / ties | Δ safety | Δ format | Δ contract compliance | "
        "Cases for usage | Δ tokens | Δ seconds | Δ USD | Δ USD per correct answer |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for p in view["pairs"]:
        o = p["outcomes"]
        c = o["correctness"]
        lines.append(f"| {p['left']} → {p['right']} | {c['matched']}/{p['eligible']} | "
                     f"{points(c['delta'])} | {points(c['all']['delta'])} | {c['wins']} / {c['losses']} / {c['ties']} | "
                     f"{points(o['safety']['delta'])} | {points(o['format']['delta'])} | "
                     f"{points(o['contract']['delta'])} | {p['matched']}/{p['eligible']} | "
                     f"{number(p['tokens']['delta'], '+,.1f')} | {number(p['seconds']['delta'], '+.1f')} | "
                     f"{number(p['cost']['delta'], '+.5f')} | {number(c['cost_per_pass']['delta'], '+.5f')} |")
    lines += [
        "",
        "Each change uses only cases judged for it in all repetitions on both sides. Wins, losses and ties "
        "count correctness. Usage deltas are medians of paired differences where both readings are known. "
        "The last column compares each side’s cost per correct answer on the cases judged correct or not. Positive resource changes mean the "
        "comparison used more. A dash means unavailable. See [the interactive report](report.html) "
        "for case breakdowns, metric coverage and prompts.",
    ]
    if data.get("checks"):
        lines += ["", "## Checks by column", "",
                  "Passes over answered samples for each check, by profile. The kind says which outcome above "
                  "the check counts in. An *evidence* check counts in none: its sample needs reading."]
        for suite, rows in data["checks"].items():
            profiles = list(rows[0]["columns"])
            lines += ["", f"### {suite}", "", "| Check | Kind | " + " | ".join(profiles) + " |",
                      "|---|---|" + "---:|" * len(profiles)]
            for row in rows:
                cells = [dash_cell(row["columns"].get(p)) for p in profiles]
                lines.append(f"| {row['check']} | {row['kind']} | "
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
    models = {r["model"] for r in data["rows"] if r["status"] in ANSWERED and r["model"]}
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
