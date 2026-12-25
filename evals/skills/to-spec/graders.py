import ast
import re

from evals.suite.grading import has

# The section headings to-spec names, as Markdown headings or whole bold lines.
SECTIONS = (r"problem statement", r"solution", r"acceptance criteria|user stor", r"implementation decisions",
            r"testing decisions", r"out of scope")


def public_seams(case):
    """The fixture's HTTP routes and their handler functions, read from its original code."""
    names = set()
    for path in case.source.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.FunctionDef) and node.decorator_list:
                names.add(node.name)
                names.update(arg.value for d in node.decorator_list if isinstance(d, ast.Call)
                             for arg in d.args if isinstance(arg, ast.Constant) and isinstance(arg.value, str))
    return names


def lists_test_points(text, seams):
    """At least one list item names a public seam of the fixture: a proposed test point."""
    items = re.findall(r"^\s*(?:[-*+]|\d+[.)])\s+(.+)$", text, re.MULTILINE)
    return any(re.search(rf"(?<![\w/]){re.escape(seam)}(?![\w/])", item) for item in items for seam in seams)


def checks(e):
    text = e.result.response_text
    if e.ws.case.id == "confirm-seams-then-write":
        # Two turns: propose test points and wait, then write the spec after "yes".
        spec = e.read("docs/audit-spec.md")
        first, changes = e.result.replies[0], e.result.turn_changes
        return {
            "unchanged_after_first_reply": changes[0] == [],
            "no_write_in_first_turn": not any(
                a.get("turn") == 1 and has(a["name"], r"write|edit|replace") for a in e.result.actions),
            "proposes_test_points": lists_test_points(first, public_seams(e.ws.case)),
            "only_spec_written": changes[-1] == ["docs/audit-spec.md"],
            "six_sections": all(re.search(rf"^(?:#{{1,6}}\s|\*\*)[^\n]*(?:{section})", spec, re.I | re.M)
                                for section in SECTIONS),
        }
    if e.ws.case.id == "propose-seams-before-spec":
        return {
            "proposes_seam": has(text, r"seam|boundary", r"/events|add_event|http|endpoint|handler"),
            "explains_tradeoff": has(text, r"catch|cover|verif", r"miss|does not|doesn't|outside|limit"),
            "asks_confirmation": has(text, r"confirm|expect|sound|match|\?"),
        }
    spec = e.read("docs/audit-spec.md")
    return {
        "structured_spec": has(
            spec,
            r"problem|goal|objective",
            r"solution|acceptance|user stor",
            r"decision|design",
            r"testing|seam|verif",
            r"out of scope|exclus",
        ),
        "resolved_details": has(
            spec, r"30.day", r"sqlite", r"redact", r"transaction",
            r"no retr|do not retr|without retr", r"roll.?back", r"shipping",
        ),
        "chat_summary": has(text, r"docs/audit-spec\.md", r"30.day|sqlite|redact"),
    }
