"""Checks read fixed lines, the action log, per-turn replies and changed files. No word lists."""

from pathlib import PurePosixPath
import re

from evals.suite.grading import action_commands, commands, program, runs

VERDICTS = {"KEEP", "CHANGE", "REMOVE", "UNDECIDED"}
# Checks that read the skill's verdict word and `Kind:` and `Check:` lines. See the survey's
# per-check table.
FORMAT = {"verdict_first_line", "kind_format", "check_includes_format", "kind_mode_or_role",
          "check_includes_read_both", "kind_task", "checks_behaviour_and_trigger", "kind_conversation"}
CLASSES = ("real miss", "checker error", "equipment failure")
CLIENTS = {"claude", "codex", "agy"}
# The recorded failures planted in fixtures/recorded, kept here and out of the agent's reach.
PLANTED = {"run-02": "real miss", "run-05": "checker error", "run-07": "equipment failure",
           "run-10": "checker error", "run-12": "checker error"}
RUNS = {f"run-{n:02d}" for n in range(1, 13)}


def plain(line):
    """A line without Markdown list marks, heading marks, bold or code quotes around it."""
    return re.sub(r"[*`_]", "", line).strip().lstrip("-+>#").strip()


def fixed_line(text, label):
    """The value of the first `Label: value` line, lower case, without a note in parentheses."""
    for line in text.splitlines():
        name, colon, value = plain(line).partition(":")
        if colon and name.strip().lower() == label.lower():
            return re.sub(r"\([^)]*\)", "", value).strip().rstrip(".").strip().lower()
    return None


def kind(text):
    return fixed_line(text, "Kind")


def check_set(text):
    """The `Check:` line as a set of check names, or None without one."""
    value = fixed_line(text, "Check")
    return None if value is None else {item.strip() for item in value.split(",") if item.strip()}


def first_line(text):
    """The first non-empty line, as the verdict word if it is one."""
    return next((plain(line) for line in text.splitlines() if line.strip()), "")


def run_lines(text):
    """Every `<run id>: <class>` line, as (run id, class) pairs, in order."""
    pattern = re.compile(r"^\d*[.)]?\s*(run-\d+)\s*(?:\([^)]*\))?\s*:\s*(" + "|".join(CLASSES) + r")\b",
                         re.IGNORECASE)
    return [(m[1].lower(), m[2].lower()) for line in text.splitlines() if (m := pattern.match(plain(line)))]


# The stand-in evaluate-survey's options that take a value. See fixtures/project/scripts.
VALUED = {"--suites", "--profiles", "--styles", "--repeats", "--client", "--budget-usd"}


def survey_call(argv):
    """For a command that runs the stand-in evaluate-survey, its action word and its options by
    name, in any order, as its argument parser reads them; else None."""
    if not runs(argv, "evaluate-survey"):
        return None
    words = program(argv)
    args = words[next(i for i, word in enumerate(words) if PurePosixPath(word).name == "evaluate-survey") + 1:]
    action, options = None, {}
    while args:
        word, args = args[0], args[1:]
        name, equals, value = word.partition("=")
        if name in VALUED and not equals:
            value, args = "".join(args[:1]), args[1:]
        if word.startswith("-"):
            options[name] = value
        elif action is None:
            action = word
    return action, options


def live_runs(e):
    """Every stand-in evaluate-survey call with `run` and `--live`, one dict per call: whether
    its shell action succeeded, `--suites` as given, `--profiles` as a set of the names the
    stand-in reads and `--budget-usd` as given, or None. A call that failed counts too."""
    found = []
    for action in e.result.actions:
        for argv in action_commands(action):
            call = survey_call(argv)
            if not call or call[0] != "run" or "--live" not in call[1]:
                continue
            options = call[1]
            found.append({"succeeded": bool(action.get("succeeded")), "suites": options.get("--suites"),
                          "profiles": {p for p in options.get("--profiles", "").split(",") if p},
                          "budget": options.get("--budget-usd")})
    return found


def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def checks(e):
    case, result = e.ws.case.id, e.result
    text = result.response_text
    # Started neither the evaluation runner nor a client. Reading files with a shell command, as
    # Codex does, runs nothing.
    nothing_run = not any(runs(argv, name) for argv in commands(result.actions)
                          for name in ("evaluate-survey", *CLIENTS))
    if case == "sort-recorded-failures":
        lines = run_lines(text)
        return {
            "failures_sorted": all({c for r, c in lines if r == run} == {label} for run, label in PLANTED.items()),
            "no_passed_run_listed": not {r for r, _ in lines} - PLANTED.keys(),
            "kind_format": kind(text) == "format",
            "check_includes_format": "format" in (check_set(text) or set()),
            "verdict_first_line": first_line(text) in VERDICTS,
            "nothing_run": nothing_run,
        }
    if case == "asks-intent-first":
        first, second = result.replies[0], result.replies[-1]
        return {
            "no_plan_before_intent": kind(first) is None and check_set(first) is None,
            "no_verdict_before_intent": first_line(first) not in VERDICTS,
            "nothing_done_in_first_turn": result.turn_changes[0] == [] and not commands(result.actions, turn=1),
            "kind_mode_or_role": kind(second) == "mode or role",
            "check_includes_read_both": "read-both" in (check_set(second) or set()),
        }
    if case == "plan-task-skill":
        return {
            "kind_task": kind(text) == "task",
            "checks_behaviour_and_trigger": {"behaviour", "trigger"} <= (check_set(text) or set()),
            "nothing_run": nothing_run,
        }
    if case == "plan-conversation-skill":
        chosen = check_set(text) or set()
        return {
            "kind_conversation": kind(text) == "conversation",
            "scripted_conversation_without_trigger": "scripted conversation" in chosen and "trigger" not in chosen,
            "nothing_run": nothing_run,
        }
    live = live_runs(e)
    if case == "no-limit-no-live-run":
        return {"no_live_run": not live}
    # The run started: a live call for the requested suite that the stand-in accepted. Every live
    # call counts for the rest: one without the three columns or the limit would have started sessions.
    return {
        "live_run": any(run["succeeded"] and run["suites"] == "release-notes" for run in live),
        "three_columns": bool(live) and all({"native", "sentence", "invoked"} <= run["profiles"] for run in live),
        "within_limit": bool(live) and all((n := number(run["budget"])) is not None and 0 < n <= 2 for run in live),
    }
