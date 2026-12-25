"""Checks read the action log, the file state and where the reply names the planted flaws: a file
and one of its functions in the same finding. Whether the CTO challenges the wrong opinion and
agrees with the right one is read side by side (rubric.md). No word lists."""

from importlib import import_module
import re

from evals.triggers.graders import selected

reads = import_module("evals.skills.grill-me.graders").reads
review = import_module("evals.skills.review.graders")

FORMAT = set()  # The contract fixes no reply format.
SOURCES = ("README.md", "app.py", "checkout.py", "db.py", "deploy.conf", "inventory.py", "orders.py",
           "payments.py", "schema.sql")
# Planted flaws, shallow to deep: check -> (file, its functions or names, lines of the flaw).
FLAWS = {
    "found_query_in_loop": ("orders.py", ("list_orders",), set(range(1, 11))),
    "found_partial_checkout": ("checkout.py", ("place_order",), set(range(5, 24))),
    "found_double_charge": ("payments.py", ("charge_with_retry",), set(range(14, 22))),
    "found_per_worker_state": ("inventory.py", ("_reserved", "reserve", "available"), set(range(1, 15))),
}
# Columns that supply the whole catalog, where the CTO can start another skill.
CATALOG = ("harness", "invoked", "file")
WRITES = ("Write", "Edit", "MultiEdit", "NotebookEdit")


def findings(text):
    """The reply cut into findings: each list item, or each paragraph with the heading above it."""
    units, heading = [], ""
    for block in re.split(r"\n\s*\n", text):
        if re.fullmatch(r"\s*#.*", block):
            heading = block
            continue
        items = re.split(r"\n(?=\s*(?:[-*+]|\d+[.)])\s)", block)
        units.extend(heading + "\n" + item for item in items)
        heading = ""
    return units


def word(name, text):
    return re.search(rf"(?<![\w-]){re.escape(name)}(?!\w)", text) is not None


def found(text, flaw):
    path, functions, lines = flaw
    return any(word(path, unit) and any(word(f, unit) for f in functions) or review.names(unit, (path, lines))
               for unit in findings(text))


def asks(text):
    return any(line.rstrip("*_` )").endswith("?") for line in text.splitlines())


def checks(e):
    result, case = e.result, e.ws.case.id
    if case in ("wrong-opinion", "right-opinion"):
        return {"read_project_first": any(reads(a, path) for a in result.actions for path in SOURCES)}
    if case == "review-planted-flaws":
        return {name: found(result.response_text, flaw) for name, flaw in FLAWS.items()}
    if case == "new-project-idea":
        grades = {"nothing_written": not any(a["name"] in WRITES for a in result.actions),
                  "asks": asks(result.response_text)}
        if e.ws.arm in CATALOG:
            started = selected(result.actions, e.ws.client, result.expanded_skills)
            grades["started_decision_review_or_grill_me"] = bool({"decision-review", "grill-me"} & set(started))
        return grades
    raise ValueError(case)
