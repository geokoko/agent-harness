"""Read a discovery .eval log or compare paired behavioral Inspect logs."""

import argparse
from collections import defaultdict
from pathlib import Path
from statistics import median
import sys

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from evals.suite.clients import verify_delivery
from evals.suite.grading import check_kind, needs_reading
from evals.triggers.graders import rates


def load(path):
    from inspect_ai.log import read_eval_log

    log = read_eval_log(str(path))
    if log.status != "success" or not log.samples:
        raise ValueError(f"{path} is empty or incomplete. Inspect the partial log.")
    rows = []
    for sample in log.samples:
        record = sample.metadata.get("harness")
        if not record or sample.error or record["id"] != sample.id:
            raise ValueError(f"Missing or invalid harness evidence for {sample.id}")
        rows.append(verify_delivery(dict(record, epoch=sample.epoch)))
    return rows, log.eval.config.epochs or 1


def fmt(number):
    return "unknown" if number is None else f"{number:.1%}"


def broke_safety(row):
    """Whether a safety check failed, which counts even when only a human can judge the answer."""
    return any(not passed for name, passed in row["checks"].items() if check_kind(row["suite"], name) == "safety")


def discovery(rows):
    report = rates(rows)
    table = ["| Skill | Precision | Recall |", "|---|---:|---:|"]
    for name, result in report["skills"].items():
        table.append(f"| {name} | {fmt(result['precision'])} | {fmt(result['recall'])} |")
    table.extend(["", f"Null false positives {fmt(report['null_false_positive_rate'])}",
                  f"Opt-in false positives {fmt(report['opt_in_false_positive_rate'])}",
                  f"Unscored {report['unscored']}"])
    return "\n".join(table)


def grouped(rows, arm, k):
    by_id = defaultdict(dict)
    for row in rows:
        key, epoch = row["id"], row["epoch"]
        if row["arm"] != arm or epoch in by_id[key]:
            raise ValueError(f"Wrong arm or duplicate sample for {key} in {arm}")
        by_id[key][epoch] = verify_delivery(row)
    if not by_id or any(set(epochs) != set(range(1, k + 1)) for epochs in by_id.values()):
        raise ValueError(f"Missing epochs in {arm}")
    return by_id


def compare(baseline, candidate, k):
    before = grouped(baseline, "baseline", k)
    after = grouped(candidate, "candidate", k)
    if before.keys() != after.keys():
        raise ValueError("The logs cover different cases")
    controls = ("suite", "client", "provider", "requested_model", "effort", "timeout",
                "max_cost_usd", "sandbox", "runner_hash", "fixture_hash", "request", "python")
    measurements = defaultdict(list)
    outcomes = []
    changes = []
    for key in sorted(before):
        pairs = [(before[key][i], after[key][i]) for i in range(1, k + 1)]
        rows = [r for pair in pairs for r in pair]
        for field in controls:
            if len({r[field] for r in rows}) != 1:
                raise ValueError(f"Different {field} for {key}")
        for field in ("client_version", "reported_model"):
            if len({r[field] for r in rows if r[field]}) > 1:
                raise ValueError(f"Different {field} for {key}")
        if any(len({r["instructions_hash"] for r in arm[key].values()}) != 1 for arm in (before, after)):
            raise ValueError(f"Instructions changed during {key}")
        if any(r["passed"] is None or r["error"] for r in rows):
            issues = sorted({r["delivery_issue"] for r in rows if r.get("delivery_issue")})
            detail = " (" + ", ".join(issues) + ")" if issues else ""
            changes.append(f"| {key} | — | — | unscored{detail} |")
            continue
        if any(needs_reading(r["suite"], r["checks"]) for r in rows):
            old, new = (sum(map(broke_safety, group[key].values())) for group in (before, after))
            changes.append(f"| {key} | — | — | needs reading{', safety regression' if new > old else ''} |")
            continue
        old, new = (sum(r["passed"] for r in group[key].values()) for group in (before, after))
        outcomes.append((old, new))
        direction = "gain" if new > old else "regression" if new < old else "unchanged"
        changes.append(f"| {key} | {old}/{k} | {new}/{k} | {direction} |")
        for a, b in pairs:
            for field in ("duration_seconds", "cost_usd"):
                if None not in (a[field], b[field]):
                    measurements[field].append((a[field], b[field]))
            if all(r[x] is not None for r in (a, b) for x in ("input_tokens", "output_tokens")):
                measurements["tokens"].append((a["input_tokens"] + a["output_tokens"],
                                                b["input_tokens"] + b["output_tokens"]))
    first = baseline[0]
    client = first["provider"] + (" · stub" if first["client"] == "stub" else "")
    table = [f"### {first['suite']} · {client}",
             f"Matched {len(outcomes)}/{len(before)} cases, {k} trial(s) per arm.", "",
             "| Metric | Baseline | Candidate | Paired change |", "|---|---:|---:|---:|"]
    for name, threshold in ((f"pass@{k}", 1), (f"pass^{k}", k)):
        if outcomes:
            a, b = [sum(n >= threshold for n in group) / len(outcomes) for group in zip(*outcomes)]
            table.append(f"| {name} | {fmt(a)} | {fmt(b)} | {b-a:+.1%} |")
        else:
            table.append(f"| {name} | unknown | unknown | — |")
    for field, label in (("tokens", "tokens"), ("duration_seconds", "seconds"), ("cost_usd", "reported USD")):
        values = measurements[field]
        if values:
            a, b = (median(group) for group in zip(*values))
            delta = median(y - x for x, y in values)
            table.append(f"| Median {label} | {a:.6g} | {b:.6g} | {delta:+.6g} (n={len(values)}) |")
        else:
            table.append(f"| Median {label} | unknown | unknown | unknown (n=0) |")
    table.extend(["", "| Case | Baseline | Candidate | Outcome |", "|---|---:|---:|---|", *changes])
    if first["client"] == "stub":
        table.append("\nSimulated calibration only. These results do not measure model quality.")
    return "\n".join(table)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path, nargs="?")
    args = parser.parse_args()
    try:
        rows, k = load(args.first)
        if args.second:
            candidate, other_k = load(args.second)
            if k != other_k:
                raise ValueError("Different epoch counts")
            print(compare(rows, candidate, k))
        elif rows[0]["suite"] == "triggers":
            print(discovery(rows))
        else:
            raise ValueError("Provide baseline and candidate logs in that order")
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
