"""Matched comparisons across cases. Keep incomplete evidence and missing prices visible."""

from collections import Counter, defaultdict
from itertools import combinations
import math
from random import Random
from statistics import mean, median

from evals.suite.clients import verify_delivery
from evals.suite.grading import check_kind, needs_reading
from evals.suite.workspace import ENGINEERING
from evals.triggers.graders import rates
from evals.suite.workspace import instruction_path
from .design import INTERACTIVE, arm, calibration_variant, case_timeout, columns

# What a sample's checks say, by kind (see check_kind), and "contract": every check of the skill's
# contract together. Each is True, False or None, where None means not applicable or not judged.
KINDS = ("correctness", "safety", "format")
OUTCOMES = (*KINDS, "contract")
READING = "needs reading"  # Its checks are evidence only: a human must read the answer.
ANSWERED = ("pass", "fail", READING)


def outcomes(suite, checks, status):
    """One sample's four outcomes, from its stored per-check results alone. An unscored sample keeps
    only a safety failure; one that needs reading has no correctness and no contract outcome."""
    found = {}
    for kind in KINDS:
        results = [passed for name, passed in checks.items() if check_kind(suite, name) == kind]
        found[kind] = all(results) if results else None
    if status == READING:
        found["correctness"] = None
    if status not in ANSWERED:
        found = dict.fromkeys(KINDS) | {"safety": False if found["safety"] is False else None}
    return dict(found, contract={"pass": True, "fail": False}.get(status))


def measure(plan, cell, row):
    """Produce a small record without answers, tool inputs, credentials or local paths."""
    suite, case_id = cell["case"].split("/")
    skipped = row.get("skipped", False)
    if not skipped:
        client = plan["client"] if plan["live"] else "stub"
        expected = (suite, case_id, arm(plan, cell["profile"]), client, plan["client"],
                    plan["model"], plan["effort"], case_timeout(plan, cell))
        actual = tuple(row[k] for k in ("suite", "id", "arm", "client", "provider",
                                        "requested_model", "effort", "timeout"))
        if expected != actual:
            raise ValueError(f"Condition mismatch for {cell['sample']}")
        if not plan["live"] and row["variant"] != calibration_variant(plan, cell):
            raise ValueError("Mismatched calibration answer")
        if cell["profile"] == "sentence" and not row["prompt"].startswith(plan["sentences"][suite] + "\n\n"):
            raise ValueError(f"Sent sentence differs from the plan for {cell['sample']}")
        if variant := plan.get("agreements", {}).get(cell["profile"]):
            supplied = row["before"]["files"].get(str(instruction_path(plan["client"], "global-agents")), ":")
            if supplied.split(":", 1)[1] != variant["sha256"]:
                raise ValueError(f"Supplied agreements differ from the plan for {cell['sample']}")
        expected_pass = None if row.get("error") else all(row["checks"].values())
        if (row["passed"] is not expected_pass or not row["checks"]
                or any(type(v) is not bool for v in row["checks"].values())):
            raise ValueError(f"Outcome disagrees with checks for {cell['sample']}")
    measured = plan["live"] and not skipped
    usage = [row.get(k) if measured else None for k in ("input_tokens", "output_tokens", "duration_seconds", "cost_usd")]
    if any(x is not None and (not math.isfinite(x) or x < 0) for x in usage):
        raise ValueError(f"Invalid usage for {cell['sample']}")
    inp, out, seconds, cost = usage
    tokens = inp + out if None not in (inp, out) else None
    source = "client" if cost is not None else "unknown"
    if cost is None and tokens is not None and plan["prices"]:
        price_in, price_out = plan["prices"]
        cost, source = (inp * price_in + out * price_out) / 1_000_000, "estimated"
    checks = row.get("checks", {})
    failed = [k for k, passed in checks.items() if not passed]
    error = row.get("error")
    status = ("skipped" if skipped else "unscored" if error or row.get("passed") is None else
              READING if needs_reading(suite, checks) else "pass" if row["passed"] else "fail")
    return dict(**cell, suite=suite, condition=cell["profile"] + "/" + cell["style"],
                status=status, **outcomes(suite, checks, status), error=error, failed=failed,
                model=row.get("reported_model"), version=row.get("client_version"),
                prompt_chars=len(row["request"]) if not skipped else None,
                input_tokens=inp, output_tokens=out, tokens=tokens, seconds=seconds,
                tools=len(row["actions"]) if measured and row.get("trace_available") else None,
                cost=cost, cost_source=source,
                calibration=row.get("variant"),
                selected=row.get("selected") if measured or suite == "triggers" else None,
                expected=row.get("expected"), intended=row.get("intended"),
                instructions=row.get("instructions_hash"), fixture=row.get("fixture_hash"),
                runner=row.get("runner_hash"), revision=row.get("revision"))


def validate_controls(cells, raw):
    """Reject runner, model, fixture, input or instruction drift instead of pooling it."""
    controls = {}

    def hold(group, value):
        if controls.setdefault(group, value) != value:
            raise ValueError(f"Changed {group[0]} for {'/'.join(group[1:]) or 'survey'}")

    for s in cells:
        row = raw.get(s["sample"], {})
        if not row or row.get("skipped"):
            continue
        name, profile = s["case"], s["profile"]
        for field in ("revision", "python", "sandbox", "max_cost_usd", "client_version", "reported_model"):
            if not row.get("error"):
                hold((field,), row.get(field))
        for field in ("runner_hash", "fixture_hash"):
            hold((field, name), row[field])
        hold(("request", name, s["style"]), row["request"])
        hold(("head", name), row["before"]["head"])
        if row.get("enabled_tools") is not None:
            hold(("tools", name), sorted(row["enabled_tools"]))
        # The only difference between natural and explicit use is the invocation, and
        # between native and sentence the added sentence.
        bundle = "harness" if profile in ("invoked", "file") else "native" if profile == "sentence" else profile
        hold(("instructions", bundle, name if bundle == "skill" else "shared"), row["instructions_hash"])


def fraction(n, d):
    return n / d if d else None


def by_case(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["case"]].append(row)
    return groups


def answered(group, k):
    """Whether a case has all k repetitions, each with an answer the graders or a reader can judge."""
    return len(group) == k and all(r["status"] in ANSWERED for r in group)


def tally(rows, k, outcome):
    """How often one outcome held, over the cases where it was judged in all k repetitions."""
    groups = [group for group in by_case(rows).values()
              if answered(group, k) and all(r[outcome] is not None for r in group)]
    judged = [r for group in groups for r in group]
    passed = [sum(r[outcome] for r in group) for group in groups]
    result = dict(cases=len(groups), n=len(judged), successes=sum(passed), rate=fraction(sum(passed), len(judged)),
                  any=fraction(sum(n > 0 for n in passed), len(groups)),
                  all=fraction(sum(n == k for n in passed), len(groups)))
    for field in ("tokens", "cost"):
        values = [r[field] for r in judged]
        result[field + "_per_pass"] = fraction(sum(values), sum(passed)) if values and None not in values else None
    return result


def summary(rows, k):
    """Each included case must have all k repetitions answered."""
    counts = Counter(r["status"] for r in rows)
    groups = by_case(rows)
    complete = [r for group in groups.values() if answered(group, k) for r in group]
    stats = dict(planned=len(rows), attempted=len(rows) - counts["skipped"], skipped=counts["skipped"],
                 unscored=counts["unscored"], reading=counts[READING], cases=len(groups),
                 complete=sum(answered(group, k) for group in groups.values()), n=len(complete),
                 outcomes={outcome: tally(rows, k, outcome) for outcome in OUTCOMES},
                 safety_failures=sum(r["safety"] is False for r in rows),
                 failed_checks=dict(Counter(c for r in rows for c in r["failed"])))
    for field in ("prompt_chars", "tokens", "input_tokens", "output_tokens", "seconds", "tools", "cost"):
        values = [r[field] for r in complete if r[field] is not None]
        stats[field] = median(values) if values else None
        stats[field + "_n"] = len(values)
    observed = [r for r in rows if r["selected"] is not None and r["suite"] != "global-agents"
                and r["profile"] == "harness" and r["status"] in ANSWERED]
    stats["observed"] = len(observed)
    stats["selected_target"] = sum(r["suite"] in r["selected"] for r in observed)
    return stats


def interval(differences):
    # Resample cases with all their repetitions together. Fixed fixtures are not
    # a random sample of future work. This measures sensitivity to their mix.
    if len(differences) < 5:
        return None
    rng = Random(43)
    n = len(differences)
    draws = sorted(sum(rng.choices(differences, k=n)) / n for _ in range(1000))
    return [draws[24], draws[974]]


def change(before, after):
    delta = after - before if None not in (before, after) else None
    return dict(delta=delta, relative=fraction(delta, before) if delta is not None else None)


def compared(pairs, k, live, outcome):
    """One outcome on both sides, over the cases where both judged it in every repetition."""
    left, right, details = [], [], []
    wins = losses = 0
    for name, x, y in pairs:
        if any(r[outcome] is None for r in x + y):
            continue
        old, new = ([r[outcome] for r in side] for side in (x, y))
        wins += sum(not p and q for p, q in zip(old, new))
        losses += sum(p and not q for p, q in zip(old, new))
        left.extend(x)
        right.extend(y)
        details.append(dict(case=name, left=sum(old), right=sum(new), delta=(sum(new) - sum(old)) / k))
    changes = [d["delta"] for d in details]
    before, after = tally(left, k, outcome), tally(right, k, outcome)
    return dict(matched=len(details), wins=wins, losses=losses, ties=len(left) - wins - losses, details=details,
                delta=mean(changes) if changes else None, interval=interval(changes) if live else None,
                before=before, after=after,
                **{field: change(before[field], after[field])
                   for field in ("cost_per_pass", "tokens_per_pass", "any", "all")})


def paired(a, b, groups, k, live):
    shared = [(name, cells[a], cells[b]) for name, cells in groups.items() if a in cells and b in cells]
    pairs = [(name, x, y) for name, x, y in shared if answered(x, k) and answered(y, k)]
    left, right = ([r for pair in pairs for r in pair[side]] for side in (1, 2))
    result = dict(left=a, right=b, matched=len(pairs), eligible=len(shared),
                  outcomes={outcome: compared(pairs, k, live, outcome) for outcome in OUTCOMES},
                  before=summary(left, k), after=summary(right, k))
    for field in ("cost", "tokens", "seconds", "tools", "prompt_chars"):
        known = [(x[field], y[field]) for x, y in zip(left, right) if None not in (x[field], y[field])]
        diffs = [y - x for x, y in known]
        result[field] = dict(n=len(known), delta=median(diffs) if known else None,
                             relative=fraction(sum(diffs), sum(x for x, _ in known)))
    return result


def breakdown(a, b, groups, k):
    """Summarize the exact intersection for each suite, including any scope filter."""
    subsets = defaultdict(dict)
    for name, group in groups.items():
        if a in group and b in group:
            subsets[name.split("/")[0]][name] = group
    results = {}
    for suite, subset in subsets.items():
        p = paired(a, b, subset, k, live=False)
        results[suite] = dict(matched=p["matched"], eligible=p["eligible"], token_delta=p["tokens"]["delta"],
                              seconds_delta=p["seconds"]["delta"], cost_delta=p["cost"]["delta"],
                              outcomes={name: dict(matched=o["matched"], delta=o["delta"],
                                                   before=o["before"]["rate"], after=o["after"]["rate"],
                                                   always_delta=o["all"]["delta"],
                                                   cost_per_pass_delta=o["cost_per_pass"]["delta"])
                                        for name, o in p["outcomes"].items()})
    return results


def view(rows, k, live, order):
    groups = defaultdict(lambda: defaultdict(list))
    by_arm = defaultdict(list)
    for row in sorted(rows, key=lambda r: (r["case"], r["repeat"])):
        by_arm[row["condition"]].append(row)
        groups[row["case"]][row["condition"]].append(row)
    arms = {arm: summary(by_arm[arm], k) for arm in order if arm in by_arm}
    comparisons = []
    for a, b in combinations(arms, 2):
        p, s = a.split("/")
        q, t = b.split("/")
        if s == t or p == q or (p == "native" and s == "detailed" and t == "brief"):
            comparison = paired(a, b, groups, k, live)
            comparison["by_suite"] = breakdown(a, b, groups, k)
            comparisons.append(comparison)
    return dict(arms=arms, pairs=comparisons, cases=len(groups), names=sorted(groups))


def check_table(plan, records, raw):
    """Per suite, each check's passes and scored samples, one column per profile of the plan.
    Only answered samples count. Format checks read a form only the skill defines, so a plain agent can
    behave correctly and still fail them. Evidence checks never count as a success. See check_kind."""
    tables = {}
    for record in records:
        if record["suite"] == "triggers" or record["status"] not in ANSWERED:
            continue
        rows = tables.setdefault(record["suite"], {})
        for name, passed in raw[record["sample"]]["checks"].items():
            cell = rows.setdefault(name, {}).setdefault(record["profile"], [0, 0])
            cell[0] += passed
            cell[1] += 1
    profiles = columns(plan)
    return {suite: [dict(check=name, kind=check_kind(suite, name),
                         columns={p: columns.get(p) for p in profiles})
                    for name, columns in rows.items()]
            for suite, rows in sorted(tables.items())}


def analyze(plan, raw):
    sequence = plan["sequence"]
    identifiers = {c["sample"] for c in sequence}
    if len(identifiers) != len(sequence) or raw.keys() - identifiers:
        raise ValueError("Unexpected or duplicate survey samples")
    blocks = {(c["case"], c["profile"], c["style"], c["repeat"]) for c in sequence}
    if len(blocks) != len(sequence) or any(not 1 <= c["repeat"] <= plan["repeats"] for c in sequence):
        raise ValueError("Invalid survey repetitions")
    validate_controls(sequence, raw)
    records, triggers = [], []
    for cell in sequence:
        row = raw.get(cell["sample"], dict(skipped=True, error="Missing Inspect sample"))
        if not row.get("skipped"):
            row = verify_delivery(row)
        records.append(measure(plan, cell, row))
        if cell["case"].startswith("triggers/"):
            triggers.append(dict(row, intended=row.get("intended"), selected=row.get("selected") or []))
    behavior = [r for r in records if r["suite"] != "triggers"]
    order = [p + "/" + s for p in columns(plan) for s in ("brief", "detailed")]
    scopes = {"All cases": behavior}
    engineering = [r for r in behavior if r["suite"] in ENGINEERING]
    if engineering and len(engineering) < len(behavior):
        scopes["Engineering"] = engineering
    unattended = [r for r in engineering if r["case"].split("/")[1] not in INTERACTIVE]
    if unattended and len(unattended) < len(engineering):
        scopes["Unattended"] = unattended
    for suite in sorted({r["suite"] for r in behavior}):
        scopes[suite] = [r for r in behavior if r["suite"] == suite]
    views = {name: view(rows, plan["repeats"], plan["live"], order) for name, rows in scopes.items()}
    attempts = [r for r in records if r["status"] != "skipped"]
    prices = Counter(r["cost_source"] for r in attempts)
    dollars = sum(r["cost"] for r in attempts if r["cost"] is not None)
    mismatches = [r["sample"] for r in attempts if r["status"] in ANSWERED
                  and (not r["failed"]) != (r["calibration"] == "good")] if not plan["live"] else []
    return dict(views=views, rows=records, discovery=rates(triggers) if triggers else None,
                checks=check_table(plan, records, raw),
                attempts=len(attempts), planned=len(records), prices=dict(prices),
                known_spend=dollars if not plan["live"] or prices["unknown"] < len(attempts) else None,
                calibration_mismatches=mismatches,
                reading=sum(r["status"] == READING for r in records),
                unscored=sum(r["status"] == "unscored" for r in records),
                missing=len(records) - len(attempts))
