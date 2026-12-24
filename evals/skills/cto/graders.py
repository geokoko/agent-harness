"""Checks read the action log, the file state and where the reply names the planted flaws: a file
and one of its functions in the same finding. Whether the CTO challenges the wrong opinion and
agrees with the right one is read side by side (rubric.md). No word lists."""

from importlib import import_module
import re

from evals.triggers.graders import selected

reads = import_module("evals.skills.grill-me.graders").reads
edited_paths = import_module("evals.skills.global-agents.graders").edited_paths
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


def findings(text):
    """The reply cut into findings: each list item or paragraph, a fenced code block included whole,
    with the headings of the section it is in. A list item keeps the indented lines after a blank
    line, such as its code excerpt. A heading's section runs to the next heading of its level or a
    higher one, so a sub-heading stays inside it."""
    units, headings, block, fence, item = [], [], [], "", False
    lines = text.split("\n")

    def close():
        if block:
            units.append("\n".join(line for _, line in headings) + "\n" + "\n".join(block))
            block.clear()
    for i, line in enumerate(lines):
        mark = line.strip()[:3]
        if fence or mark in ("```", "~~~"):
            fence = "" if fence and mark == fence else fence or mark
            block.append(line)
        elif heading := re.match(r" {0,3}(#{1,6})(?:\s|$)", line):
            close()
            item = False
            headings = [h for h in headings if h[0] < len(heading[1])] + [(len(heading[1]), line)]
        elif re.match(r"\s*(?:[-*+]|\d+[.)])\s", line):
            close()
            item = True
            block.append(line)
        elif line.strip():
            block.append(line)
        elif not (item and next((rest[:1].isspace() for rest in lines[i + 1:] if rest.strip()), False)):
            close()
            item = False
    close()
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
        grades = {"nothing_written": not any(edited_paths(a) for a in result.actions),
                  "asks": asks(result.response_text)}
        if e.ws.arm in CATALOG:
            started = selected(result.actions, e.ws.client, result.expanded_skills)
            grades["started_decision_review_or_grill_me"] = bool({"decision-review", "grill-me"} & set(started))
        return grades
    raise ValueError(case)
