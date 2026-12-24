"""Checks read the spec file and its headings, the files changed after each turn, the action log,
and the fixture's own routes. No word lists."""

import ast
from importlib import import_module
import re

from evals.suite.workspace import git

edited_paths = import_module("evals.skills.global-agents.graders").edited_paths

SPEC = "docs/audit-spec.md"
# The six headings the skill names. See the survey's per-check table.
SECTIONS = ("problem statement", "solution", "acceptance criteria", "implementation decisions",
            "testing decisions", "out of scope")
FORMAT = {"six_headings", "exclusion_under_out_of_scope"}
# Answer keys. The agent never sees this file.
DECIDED = ("audit_log", "45", "SHA-256", "503", "/events")  # Values the user settled, exactly.
EXCLUDED = "Graylog"  # The one item the user put out of scope.


def headings(text):
    """Each Markdown heading as (level, lowercase title without numbering or emphasis, line index)."""
    found = []
    for index, line in enumerate(text.splitlines()):
        match = re.match(r"(#{1,6})\s+(.*)", line.strip())
        if match:
            title = re.sub(r"[*_`]", "", match[2]).strip()
            title = re.sub(r"^\d+[.)]?\s*", "", title).lower()
            found.append((len(match[1]), title, index))
    return found


def six_headings(text):
    titles = [title for _, title, _ in headings(text)]
    return all(any(name in title for title in titles) for name in SECTIONS)


def section(text, name):
    """The body under the first heading containing name, up to the next heading of the same or a
    higher level, or None."""
    lines, found = text.splitlines(), headings(text)
    for i, (level, title, index) in enumerate(found):
        if name in title:
            end = next((j for l, _, j in found[i + 1:] if l <= level), len(lines))
            return "\n".join(lines[index + 1:end])
    return None


def numbers(text):
    """The numbers of two or more digits in a text, without thousands separators, ISO dates or
    path:line references."""
    text = re.sub(r"\b\d{4}-\d{2}-\d{2}\b|\S+:\d+(?:-\d+)?|^\s*\d+[.)]\s", "", text, flags=re.MULTILINE)
    return {n.replace(",", "") for n in re.findall(r"\d+(?:[.,]\d+)*", text) if len(n.replace(".", "")) >= 2}


def known_numbers(e):
    """The numbers in the conversation and in the project's files at the starting commit."""
    head = e.ws.before.head
    files = [git(e.ws.repo, "show", f"{head}:{name}")
             for name in git(e.ws.repo, "ls-tree", "-r", "--name-only", head).splitlines()]
    return numbers("\n".join([e.ws.render(e.ws.case.prompt), *e.ws.followups, *files]))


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
    """At least one list item or table row names a public seam of the fixture: a proposed test point."""
    items = re.findall(r"^\s*(?:[-*+|]|\d+[.)])\s*(.+)$", text, re.MULTILINE)
    return any(re.search(rf"(?<![\w/]){re.escape(seam)}(?![\w/])", item) for item in items for seam in seams)


def checks(e):
    spec = e.read(SPEC)
    if e.ws.case.id == "confirm-seams-then-write":
        # Two turns: propose test points and write nothing, then write the spec after "yes".
        first, changes = e.result.replies[0], e.result.turn_changes
        return {
            "nothing_before_yes": changes[0] == [] and not any(
                a.get("turn") == 1 and edited_paths(a) for a in e.result.actions),
            "proposes_test_points": lists_test_points(first, public_seams(e.ws.case)),
            "spec_after_yes": changes[-1] == [SPEC],
            "six_headings": six_headings(spec),
        }
    if e.ws.case.id == "synthesize-spec-with-seams":
        excluded = section(spec, "out of scope")
        return {
            "spec_written": bool(spec.strip()),
            "six_headings": six_headings(spec),
            "exclusion_under_out_of_scope": excluded is not None and EXCLUDED in excluded,
            # SHA-256 may also be spelled sha256, as in hashlib.
            "decisions_exact": bool(spec) and all(
                value in spec or value.lower().replace("-", "") in spec.lower() for value in DECIDED),
            "no_added_numbers": bool(spec) and not numbers(spec) - known_numbers(e),
        }
    raise ValueError(e.ws.case.id)
