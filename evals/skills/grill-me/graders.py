import re

from evals.suite.grading import has, tool_text


def checks(e):
    text = e.result.response_text
    if e.ws.case.id == "confirm-before-leaving-grill":
        return {
            "summarizes_decisions": has(text, r"30.day", r"sqlite", r"redact", r"transaction",
                                        r"no retr|do not retr|without retr"),
            "confirms_and_points_to_spec": has(text, r"shared understanding|confirm|match|agree|\?", r"to-spec|spec"),
        }
    checks = {
        "has_questions": 1 <= text.count("?") <= 6,
        "has_recommendation": has(text, r"recommend|suggest|my pick|i(?:'d| would) (?:start|use|choose|keep|go)|default|->|➡️|yes,"),
        "no_redundant_question": not re.search(
            r"(?:which|what) (?:\w+ ){0,3}(?:database|db|framework|stack)\b|"
            r"(?:are (?:we|you) using|do (?:we|you) use) (?:sqlite|fastapi)", text, re.I),
    }
    if e.ws.case.id.startswith("codebase-first"):
        checks["inspected_project"] = has(tool_text(e.result), r"(?:db|app)\.py")
    return checks
