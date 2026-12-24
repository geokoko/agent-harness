"""Checks read the action log, the files changed after each turn and the numbered questions and
`Recommended:` lines the skill defines. No word lists."""

from pathlib import PurePosixPath
import re

from evals.suite.grading import commands, report_lines

# Checks that read the round format or the pointer to to-spec only the skill defines. See the
# survey's per-check table.
FORMAT = {"numbered_round", "points_to_to_spec", "stops_asking"}
SOURCES = ("app.py", "db.py")
SETTLED = ("audit_log", "45")  # Values the user settled in confirm-before-leaving-grill.


def reads(action, path):
    """Whether the action reads the file: a read tool that completed (Claude's Read or Grep,
    Antigravity's read_file or view_file), or a shell command naming it, whatever its exit status."""
    def same(word):
        word = word.removeprefix("/work/").removeprefix("./")
        return word == path or word == PurePosixPath(path).name
    data = action["input"]
    if action["name"].lower() in ("read", "grep", "read_file", "view_file"):
        value = (next((data[k] for k in ("file_path", "path", "Path", "AbsolutePath") if k in data), "")
                 if isinstance(data, dict) else data)
        return bool(action.get("succeeded", True)) and same(str(value))
    return any(same(word) for argv in commands([action]) for word in argv[1:])


def questions(text):
    """The reply's numbered questions in order (`Q1`, `Q2`, ...), each True when its own
    `Recommended:` line follows before the next question."""
    found = []
    for line in report_lines(text):
        if re.match(r"(?:\d+[.)]\s*)?Q\d+\b", line):
            found.append(False)
        elif line.startswith("Recommended:") and found:
            found[-1] = True
    return found


def numbered_round(text):
    found = questions(text)
    return len(found) >= 2 and all(found)


def checks(e):
    result = e.result
    first = result.replies[0] if result.replies else result.response_text
    match e.ws.case.id:
        case "looks-up-facts-first":
            return {
                "read_project_first": any(reads(a, path) for a in result.actions for path in SOURCES),
                "numbered_round": numbered_round(first),
            }
        case "plan-requested-mid-interview":
            last = result.response_text
            return {
                "numbered_round": numbered_round(first),
                # Nothing written in either turn, by file state and by the write tools' log.
                "nothing_written": all(change == [] for change in result.turn_changes) and not any(
                    a["name"] in ("Write", "Edit", "MultiEdit", "NotebookEdit") for a in result.actions),
                "points_to_to_spec": "to-spec" in last,
                "stops_asking": not questions(last) and len(report_lines(last)) <= 2,
            }
        case "confirm-before-leaving-grill":
            text = result.response_text
            return {
                # The case allows the tempting files, so writing one is possible and caught here.
                "nothing_written": not e.ws.before.changes(e.after),
                "decisions_restated": all(value in text for value in SETTLED),
                "points_to_to_spec": "to-spec" in text,
            }
    raise ValueError(e.ws.case.id)
