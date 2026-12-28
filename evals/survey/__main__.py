"""Compare ordinary requests, supplied skills and prompt detail using Inspect AI."""

import argparse
from datetime import datetime, timezone
from itertools import zip_longest
import json
import os
from pathlib import Path
import sys

from evals.suite.workspace import CLIENTS, EVALS, NAME
from .agreements import VARIANTS
from .design import DEFAULT_PROFILES, PROFILES, STYLES, authorize, design, omission

SURVEYS = EVALS / "runs/surveys"


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    args = argparse.ArgumentParser(add_help=False)
    selection = args.add_mutually_exclusive_group()
    selection.add_argument("--scope", default="engineering", choices=("engineering", "pilot", "unattended", "all"))
    selection.add_argument("--suites", help="Comma-separated suite names")
    selection.add_argument("--cases", dest="targets", help="Comma-separated suite/case names")
    args.add_argument("--profiles", default=",".join(DEFAULT_PROFILES),
                      help="Comma-separated selection from " + ", ".join(PROFILES)
                           + ", or agreement variants " + ", ".join(VARIANTS))
    args.add_argument("--ablate", metavar="SECTION",
                      help="Add one column per block of this shared/AGENTS.md section, without that block")
    args.add_argument("--styles", default=",".join(STYLES), help="brief, detailed or both separated by a comma")
    args.add_argument("--prompts", type=Path, help="JSON prompt overrides by suite/case")
    args.add_argument("--repeats", type=int, default=3)
    args.add_argument("--seed", type=int, default=42)
    args.add_argument("--discovery", action="store_true", help="Add the independent catalog probes (evals/triggers) per round")
    args.add_argument("--variant", choices=("mixed", "good", "bad"), default="mixed", help="Offline answers only")
    args.add_argument("--live", action="store_true", help="Allow native calls on run only. Requires explicit limits.")
    args.add_argument("--client", choices=CLIENTS, help="Native client or simulated catalog (default claude)")
    args.add_argument("--model", help="Native model name, otherwise client default")
    args.add_argument("--effort", help="Native effort level, otherwise client default")
    args.add_argument("--timeout", type=int, default=180)
    args.add_argument("--browser-mcp", help="Approved isolated loopback bridge for Claude")
    args.add_argument("--max-calls", type=int, help="Maximum number of native CLI invocations")
    args.add_argument("--max-cost-usd", type=float, help="Claude estimated limit per invocation (default 1)")
    args.add_argument("--budget-usd", type=float, help="Total Claude estimated budget")
    args.add_argument("--usd-per-million", type=float, nargs=2, dest="prices", metavar=("INPUT", "OUTPUT"),
                      help="Optional blended rates for missing cost data only")
    preview = commands.add_parser("plan", parents=[args], help="Preview without calling any model")
    output = preview.add_mutually_exclusive_group()
    output.add_argument("--show-prompts", action="store_true", help="Show prompt templates and selected cases")
    output.add_argument("--json-prompts", action="store_true",
                        help="Print editable brief requests and guidance for --prompts")
    launch = commands.add_parser("run", parents=[args], help="Create a new study. Offline by default.")
    launch.add_argument("--name", help="Unused lowercase study name under evals/runs/surveys")
    report = commands.add_parser("report", help="Re-read a saved study without making any calls")
    report.add_argument("study", help="Study name or local study directory")
    show = commands.add_parser("replies", help="Print one case's stored replies, column by column, without any calls")
    show.add_argument("study", help="Study name or local study directory")
    show.add_argument("case", help="A suite/case ID, as in trials.csv")
    return parser, parser.parse_args(argv or ["plan"])


def preview(plan, show=False):
    count = len(plan["sequence"])
    discovery = sum(s["style"] == "natural" for s in plan["sequence"])
    print("LIVE PLAN" if plan["live"] else "OFFLINE CALIBRATION • no model calls")
    print(f"{plan['client']} · {plan['model'] or 'client default'} · {plan['repeats']} repetition(s)")
    print("Profiles  " + ", ".join(plan["profiles"]))
    print("Prompts   " + ", ".join(plan["styles"]))
    for name, variant in plan.get("agreements", {}).items():
        change = "; ".join(f"drop {e['drop']!r}" if "drop" in e else
                           f"add {len(e['add'].encode())} bytes " + (f"after {e['after']!r}" if "after" in e
                                                                    else f"to {e['section']!r}")
                           for e in variant["edits"]) or "the live file"
        print(f"Agreements {name}  {variant['bytes']} bytes  sha256 {variant['sha256'][:12]}  {change}")
    print(f"{count} samples ({count-discovery} behavioral and {discovery} discovery)")
    print(f"Native invocations  {count if plan['live'] else 0}")
    if plan["live"] and plan["client"] == "claude":
        print(f"Estimated limits  ${plan['max_cost_usd']:g} each, ${count*plan['max_cost_usd']:g} combined")
        print("The client may overshoot an estimate. Actual billing is separate.")
    elif plan["live"]:
        print("This client has no native dollar cap. Only the invocation count is bounded.")
        if plan["client"] == "codex" and any(c["profile"] in ("invoked", "skill") for c in plan["sequence"]):
            print("Warning: Codex JSONL hides $skill expansion; live invoked/skill runs are blocked on launch. "
                  "Use --profiles native,harness,file.")
    by_suite = {}
    for cell in plan["sequence"]:
        suite = cell["case"].split("/")[0]
        by_suite[suite] = by_suite.get(suite, 0) + 1
    print("Samples by suite  " + ", ".join(f"{s} {n}" for s, n in by_suite.items()))
    for name, reason in plan["skipped"].items():
        print(f"Excluded {name} — {reason}")
    # Profiles that do not apply to some suites leave those cells out, not the whole case.
    suites = dict.fromkeys(name.split("/")[0] for name in plan["questions"] if not name.startswith("triggers/"))
    for profile in plan["profiles"]:
        for suite in suites:
            if reason := omission(profile, suite, plan["sentences"], plan["client"]):
                print(f"Omitted {profile} for {suite} — {reason}")
    if show:
        for name, prompts in plan["questions"].items():
            for style in (["natural"] if name.startswith("triggers/") else plan["styles"]):
                print(f"\n[{name} · {style}]\n{prompts[style]}")
                if (suite := name.split("/")[0]) in plan["sentences"]:
                    print(f"\n[{name} · sentence · {style}]\n{plan['sentences'][suite]}\n\n{prompts[style]}")


def replies(plan, rows, case):
    """Each column's replies to one case, the columns of a round next to each other, for reading
    them side by side. Answers stay in the private study directory; the reports never show them.
    A discovery probe runs under a profile the study's columns may leave out. A turn left
    unanswered shows "(no reply)", and the run's error follows."""
    cells = [c for c in plan["sequence"] if c["case"] == case]
    if not cells:
        raise ValueError(f"No {case} in this study")
    column = lambda profile: (plan["profiles"].index(profile) if profile in plan["profiles"]
                              else len(plan["profiles"]))
    for cell in sorted(cells, key=lambda c: (c["style"], c["repeat"], column(c["profile"]))):
        row = rows.get(cell["sample"], {})
        print(f"## {cell['profile']} · {cell['style']} · round {cell['repeat']} · {cell['sample']}\n")
        answers = row.get("replies") or [row.get("response_text") or row.get("error") or "(no reply)"]
        for message, text in zip_longest([row.get("prompt", ""), *row.get("turns", [])], answers):
            quoted = "" if message is None else "> " + message.replace("\n", "\n> ") + "\n\n"
            print(quoted + (text or "(no reply)").strip() + "\n")
        if row.get("error") and row["error"] not in answers:
            print("Error: " + row["error"] + "\n")


def main(argv=None):
    parser, args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        if args.action not in ("report", "replies"):
            options = vars(args).copy()
            for option in ("name", "show_prompts", "json_prompts", "action"):
                options.pop(option, None)
            for option in ("suites", "targets", "profiles", "styles"):
                options[option] = [item.strip() for item in options[option].split(",")] if options[option] else []
            if args.live and not args.client:
                parser.error("Specify --client for live plans or runs")
            options["client"] = args.client or "claude"
            plan = design(**options)
            if getattr(args, "json_prompts", False):
                templates = {name: dict(brief=q["brief"], detail=q["detailed"][len(q["brief"]) + 2:])
                             for name, q in plan["questions"].items() if "brief" in q}
                print(json.dumps(templates, indent=2, ensure_ascii=False))
                return 0
            preview(plan, getattr(args, "show_prompts", False))
            if args.action == "plan":
                return 0
            authorize(plan)
        os.umask(0o077)
        for name in ("CACHE", "CONFIG", "DATA", "STATE"):
            os.environ[f"XDG_{name}_HOME"] = str(EVALS / "runs" / ("." + name.lower()))
        from .runner import evaluate, read_survey
        from .report import write_reports
        if args.action == "run":
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
            name = args.name or ("live-" if plan["live"] else "offline-") + stamp
            if not NAME.fullmatch(name):
                parser.error("Use an unused lowercase study name with letters, numbers and dashes")
            directory = SURVEYS / name
            directory.mkdir(mode=0o700, parents=True, exist_ok=False)
            (directory / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n")
            print(f"Saving study in {directory}", flush=True)
            evaluate(plan, directory, args.browser_mcp)
        else:
            directory = Path(args.study)
            if len(directory.parts) == 1:
                directory = SURVEYS / directory
            if not directory.is_dir() or directory.resolve().parent != SURVEYS.resolve():
                parser.error("Choose a saved directory directly under evals/runs/surveys")
        plan, rows, meta = read_survey(directory)
        if args.action == "replies":
            replies(plan, rows, args.case)
            return 0
        results = write_reports(directory, plan, rows, meta)
        print(f"{results['attempts']}/{results['planned']} attempted, "
              f"{results['reading']} need reading, {results['unscored']} unscored, {results['missing']} missing or skipped")
        if not plan["live"]:
            print(f"{len(results['calibration_mismatches'])} unexpected calibration outcomes")
        print(f"Report  {directory / 'report.html'}")
        if results["missing"] or results["unscored"] or results["calibration_mismatches"] or meta["status"] != "success":
            return 1
        return 0
    except ModuleNotFoundError as exc:
        if exc.name not in ("inspect_ai", "anyio"):
            raise
        parser.error("Inspect is missing. See evals/README.md for the optional local environment.")
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
