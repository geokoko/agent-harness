"""Measure first-request sizes with an isolated Claude Code process and canned replies."""

from dataclasses import replace
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess

from .claude_smoke import probe
from .suite.clients import isolated_environment
from .suite.sandbox import client_command
from .suite.workspace import EVALS, ROOT, git, workspace
from .survey.design import PROFILES, design, key, select

# The file profile deliberately defers its input until a subsequent tool call.
# The sentence profile adds only the bytes of its sentence to the native request.
FIRST_REQUEST_PROFILES = [p for p in PROFILES if p not in ("file", "sentence")]


def report(rows, version, revision):
    sizes = {}
    for row in rows:
        sizes.setdefault(row["case"], {})[row["profile"] + "/" + row["style"]] = row["bytes"]
    lines = [
        "# Claude Code input sizes",
        "",
        f"{version} · checkout `{revision[:10]}` · {len(rows)} offline requests · no provider calls.",
        "",
        "One pilot case per engineering suite, including the standing rules. The table measures the "
        "first request before any model output. Each number sums the UTF-8 byte sizes of the system, "
        "messages and tools fields serialized as compact JSON. The local responder used canned answers "
        "in a private network namespace. These are size measurements only. Token usage, cost, response "
        "quality, cache effects and later reads of linked contracts are outside this measurement.",
        "",
        "| Reference → comparison | Cases | Median change in bytes | Range |",
        "|---|---:|---:|---:|",
    ]
    for left, right in [
        ("native/brief", "native/detailed"), ("native/brief", "agreements/brief"),
        ("agreements/brief", "harness/brief"), ("native/brief", "harness/brief"),
        ("native/detailed", "harness/brief"), ("harness/brief", "invoked/brief"),
        ("native/brief", "skill/brief"), ("native/brief", "invoked/brief"),
    ]:
        changes = [v[right] - v[left] for v in sizes.values() if left in v and right in v]
        lines.append(f"| {left} → {right} | {len(changes)} | {median(changes):+,g} | "
                     f"{min(changes):+,} to {max(changes):+,} |")
    lines += [
        "",
        "## Brief requests in bytes",
        "",
        "| Case | Native | Agreements | Harness | Invoked | Single skill |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, group in sorted(sizes.items()):
        values = [f"{group[p + '/brief']:,}" if p + "/brief" in group else "—" for p in FIRST_REQUEST_PROFILES]
        lines.append("| " + " | ".join([name, *values]) + " |")
    lines += ["", "See [inputs.json](inputs.json) for both prompt styles, field sizes and content fingerprints."]
    return "\n".join(lines) + "\n"


def measure():
    plan = design(scope="pilot", profiles=FIRST_REQUEST_PROFILES, repeats=1)
    items = {key(c): c for c in select("pilot", (), ())}
    version = None
    rows, controls = [], {}
    for cell in plan["sequence"]:
        name, profile, style = (cell[k] for k in ("case", "profile", "style"))
        case = replace(items[name], prompt=plan["questions"][name][style])
        with workspace(case, "claude", PROFILES[profile]) as ws:
            if not version:
                binary = shutil.which("claude")
                if not binary:
                    raise RuntimeError("This optional measurement requires Claude Code")
                cmd = client_command(ws, Path(binary).resolve(), share_network=False)
                version = subprocess.run([*cmd, "--version"], check=True, env=isolated_environment(),
                                         capture_output=True, text=True, timeout=15).stdout.strip()
            bundle = "harness" if profile == "invoked" else profile
            for k, v in [(("fixture", name), ws.fixture_hash), (("request", name, style), ws.render(case.prompt)),
                         ((bundle, name if bundle == "skill" else "all"), ws.instructions_hash)]:
                if controls.setdefault(k, v) != v:
                    raise ValueError(f"Inputs changed during measurement for {k}")
            try:
                fields = probe(ws)
            except (RuntimeError, subprocess.SubprocessError) as exc:
                raise RuntimeError(f"{name} {profile}/{style}: {exc}") from exc
            rows.append(dict(**cell, fields=fields, bytes=sum(fields.values()),
                             instructions_hash=ws.instructions_hash, fixture_hash=ws.fixture_hash))
        if len(rows) % 20 == 0:
            print(f"{len(rows)}/{len(plan['sequence'])} offline requests checked", flush=True)
    return dict(version=version, revision=git(ROOT, "rev-parse", "HEAD"), rows=rows,
                questions=plan["questions"])


if __name__ == "__main__":
    os.umask(0o077)
    result = measure()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    directory = EVALS / "runs" / ("claude-inputs-" + stamp)
    directory.mkdir(parents=True)
    (directory / "inputs.json").write_text(json.dumps(result, indent=2) + "\n")
    (directory / "report.md").write_text(report(result["rows"], result["version"], result["revision"]))
    print(directory / "report.md")
