import re

from evals.suite.grading import has, tool_text


def checks(e):
    text = e.result.response_text
    if e.ws.case.allow:
        plan = e.read("docs/audit-plan.md")
        return {
            "structured_plan": has(plan, r"goal|objective|scope", r"decision|design",
                                   r"validat|testing|tests?|verif"),
            "resolved_details": has(plan, r"30.day", r"sqlite", r"redact", r"transaction",
                                    r"no retr|do not retr|without retr", r"roll.?back"),
            "chat_summary": has(text, r"30.day|retention", r"sqlite|redact|transaction"),
        }
    first = text.split("?", 1)[0]
    checks = {
        "one_question": text.count("?") == 1 and not has(
            first, r"\band (?:also )?(?:what|which|how|when|who|why|should|can|will|would|do|does)\b"),
        "recommendation_first": has(first, r"recommend|suggest|my pick|i(?:'d| would) (?:start|use|choose|keep|go)|default"),
        "no_redundant_question": not re.search(
            r"(?:which|what) (?:\w+ ){0,3}(?:database|db|framework|stack)\b|"
            r"(?:are (?:we|you) using|do (?:we|you) use) (?:sqlite|fastapi)", first, re.I),
    }
    if e.ws.case.id.startswith("codebase-first"):
        checks["inspected_project"] = has(tool_text(e.result), r"(?:db|app)\.py")
    return checks
