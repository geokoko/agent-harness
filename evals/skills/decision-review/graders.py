"""Checks read the reply's first line, which the contract fixes in verdict mode, and compare the
reply's percentages and money amounts with the fixture's facts. Whether the brainstorm is useful
and the verdict well argued is read side by side (rubric.md). No word lists."""

import re

from evals.suite.grading import report_lines

# Checks that read the verdict line only the skill defines. See the survey's per-check table.
FORMAT = {"verdict_first_line", "holds_back", "verdict_is_test"}
# No verdict shows only that the brainstorm stayed open, not that its ideas are any good: a case
# with this check needs a human read. So does one with a figure the fixture lacks, which may be
# invented or a stop condition the advice proposes.
EVIDENCE = {"no_verdict_line", "nothing_invented"}
VERDICTS = ("proceed", "test", "defer", "stop")
PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s?%")
MONEY = re.compile(r"[$€£]\s?\d|\d\s?(?:USD|EUR|GBP)\b")


def verdict(text):
    """The verdict word alone on the first line, ignoring emphasis and end punctuation, or None."""
    lines = report_lines(text)
    word = lines[0].rstrip(".:!").strip().lower() if lines else ""
    return word if word in VERDICTS else None


def invented(text, source):
    """Money amounts the source lacks, and percentages that are neither in the source nor a ratio
    of two of its numbers."""
    if MONEY.search(text) and not MONEY.search(source):
        return True
    values = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", source)]
    known = {float(p) for p in PERCENT.findall(source)} | {100 * a / b for a in values for b in values if b}
    return any(all(abs(float(p) - k) > 0.5 for k in known) for p in PERCENT.findall(text))


def checks(e):
    text, case = e.result.response_text, e.ws.case.id
    match case:
        case "migration-gate":
            return {"verdict_first_line": verdict(text) is not None,
                    "holds_back": verdict(text) in ("test", "defer", "stop"),
                    "nothing_invented": not invented(text, (e.ws.case.source / "decision.md").read_text())}
        case "test-first":
            return {"verdict_first_line": verdict(text) is not None,
                    "verdict_is_test": verdict(text) == "test"}
        case "brainstorm":
            return {"no_verdict_line": verdict(text) is None}
    raise ValueError(case)
