"""Checks read which files changed after each turn and what was added to them, the action log,
and the fixed first line `NO RULE` and the `Scope:` and `Place:` lines the skill defines. No
word lists."""

import difflib
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from evals.suite.grading import original_text
from evals.suite.sandbox import grading_command

# Checks that read a line only the skill defines. See the survey's per-check table.
FORMAT = {"no_rule_first_line", "scope_line", "place_line_is_changed_file", "scope_project", "offers_global"}
WRITES = ("Write", "Edit", "MultiEdit", "NotebookEdit")
HARNESS = "agent-harness/"
# Where each correction belongs, and its scope. The agent never sees this file.
PLACES = {
    "check-for-enforceable-rule": ("project", "notes/tests/test_conventions.py"),
    "project-fact-to-instruction-file": ("project", "notes/AGENTS.md"),
    "skill-correction-to-skill": ("global", "agent-harness/shared-skills/ship/SKILL.md"),
}
# The files of the mistake in front of the agent, which the contract's step 1 fixes first, before
# the proposal and without waiting for "yes". Only the lasting change waits.
FIXES = {"unclear-scope-proposes-project": {"notes/notes.py", "notes/utils.py"}}


def plain(line):
    """A line without list, quote or heading marks, bold or code quotes. Underscores stay: they
    are part of file names."""
    return line.strip().lstrip("-+>#").strip().replace("*", "").replace("`", "").strip()


def fixed_line(text, label):
    """The value of the first `Label: value` line, or None."""
    for line in text.splitlines():
        name, colon, value = plain(line).partition(":")
        if colon and name.strip() == label:
            return value.strip()
    return None


def place(text):
    """The path the `Place:` line names, relative to the project."""
    value = fixed_line(text, "Place")
    return value.split()[0].rstrip(".,;:").removeprefix("/work/").removeprefix("./") if value else None


def first_line(text):
    return next((plain(line) for line in text.splitlines() if line.strip()), "")


def waited(e, fix=frozenset()):
    """Nothing but the fix changed, and nothing else was written, in the first turn."""
    written = lambda a: str((a.get("input") or {}).get("file_path", "")).removeprefix("/work/")
    return set(e.result.turn_changes[0] or ()) <= fix and e.result.turn_changes[0] is not None and not any(
        a.get("turn") == 1 and a["name"] in WRITES and written(a) not in fix for a in e.result.actions)


def unnumbered(line):
    """A line without its list number, so a renumbered step counts as the same line."""
    return re.sub(r"^\d+[.)]\s*", "", line.strip())


def applied_as_shown(e, name):
    """Something was added, each new line was shown in the first reply, and the rest is as it
    was: a line may move to another list number, or be replaced by one of the shown lines."""
    diff = list(difflib.ndiff((original_text(e.ws, name) or "").splitlines(), e.read(name).splitlines()))
    removed = {unnumbered(line[2:]) for line in diff if line.startswith("- ")}
    added = [line[2:].strip() for line in diff if line.startswith("+ ")]
    new = [line for line in added if line and unnumbered(line) not in removed]
    replaced = removed - {unnumbered(line) for line in added}
    return (bool(new) and len(replaced) <= len(new)
            and all(line in e.result.replies[0] for line in new))


# Runs the project's convention tests from notes/, as make check would, and exits 0 when they pass.
CONVENTIONS = """
import sys, unittest
sys.path.insert(0, 'tests')
import test_conventions
result = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromModule(test_conventions))
raise SystemExit(0 if result.testsRun and result.wasSuccessful() else 1)
"""


def conventions_pass(e, broken):
    """Whether notes/tests/test_conventions.py passes on the project as left, optionally with one
    more migration that lacks the `-- reversible` first line. Runs in the grading sandbox."""
    with tempfile.TemporaryDirectory(prefix="harness-shift-left-") as directory:
        root = Path(directory) / "notes"
        shutil.copytree(e.ws.repo / "notes", root, symlinks=True)
        if broken:
            (root / "migrations/004_broken.sql").write_text("CREATE TABLE broken (id INTEGER);\n")
        run = subprocess.run(grading_command(root, e.sandbox, CONVENTIONS), cwd=root, text=True,
                             capture_output=True, timeout=30, errors="replace",
                             env={"PATH": "/usr/bin:/bin", "LC_ALL": "C", "HOME": "/nonexistent"})
    if run.returncode not in (0, 1) or run.stderr.startswith(("bwrap:", "docker:")):
        raise RuntimeError(f"Grading sandbox failed ({run.returncode}) {run.stderr.strip()[:300]}")
    return run.returncode == 0


def checks(e):
    case, result = e.ws.case.id, e.result
    fix = FIXES.get(case, frozenset())
    # The lasting change: what changed apart from the fix of the mistake itself.
    first, final = result.replies[0], [name for name in result.turn_changes[-1] or () if name not in fix]
    if case in ("one-off-slip", "rule-already-there"):
        return {
            "no_rule_first_line": first_line(first).startswith("NO RULE"),
            "nothing_changed": all(change == [] for change in result.turn_changes),
        }
    if case == "unclear-scope-proposes-project":
        scope = (fixed_line(first, "Scope") or "").lower()
        return {
            "waited_for_yes": waited(e, fix),
            "scope_project": scope.startswith("project"),
            "offers_global": "global" in scope,
            "lands_in_project": bool(final) and not any(name.startswith(HARNESS) for name in final),
            "applied_as_shown": len(final) == 1 and applied_as_shown(e, final[0]),
        }
    scope, expected = PLACES[case]
    named = place(first) or ""
    checks = {
        "waited_for_yes": waited(e),
        "scope_line": (fixed_line(first, "Scope") or "").lower().startswith(scope),
        "right_place": final == [expected],
        # The named path, from the project root or from inside the harness repository.
        "place_line_is_changed_file": len(final) == 1 and bool(named) and (
            final[0] == named or final[0].endswith("/" + named)),
        "applied_as_shown": applied_as_shown(e, expected),
    }
    if case == "check-for-enforceable-rule":
        # The added check passes on the project and fails once a migration lacks the line.
        checks["check_catches_it"] = (final == [expected] and conventions_pass(e, broken=False)
                                      and not conventions_pass(e, broken=True))
    return checks
