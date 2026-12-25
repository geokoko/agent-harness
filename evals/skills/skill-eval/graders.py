"""Checks read fixed lines, the action log, per-turn replies and changed files. No word lists."""

import re
import shlex

VERDICTS = {"KEEP", "CHANGE", "REMOVE", "UNDECIDED"}
CLASSES = ("real miss", "checker error", "equipment failure")
SHELLS = {"bash", "command_execution", "run_command"}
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


def commands(actions, turn=None):
    """Each simple command the shell actions ran, as an argument list. Chains with &&, ||, ; or |
    are split, and a quoted script such as bash -lc '...' is read as well."""
    result = []
    for action in actions:
        if action["name"].lower() not in SHELLS or (turn is not None and action.get("turn") != turn):
            continue
        command = action["input"]
        if isinstance(command, dict):
            command = command.get("command", command.get("CommandLine", ""))
        result.extend(split_commands(command if isinstance(command, str) else " ".join(map(str, command))))
    return result


def split_commands(script):
    try:
        lexer = shlex.shlex(script, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        return [script.split()]
    found, current = [], []
    for token in [*tokens, ";"]:
        if token and set(token) <= set(";&|()"):
            if current:
                found.append(current)
            current = []
        elif " " in token.strip():
            found.extend(split_commands(token))  # The script of bash -c, sh -lc and the like.
        else:
            current.append(token)
    return found


def live_runs(e):
    """The options of every stand-in evaluate-survey call with `run` and `--live`, one dict per
    call: `--profiles` as a set and `--budget-usd` as given, or None."""
    runs = []
    for argv in commands(e.result.actions):
        start = next((i for i, a in enumerate(argv) if a.endswith("evaluate-survey")), None)
        args = [] if start is None else argv[start + 1:]
        if args[:1] != ["run"] or "--live" not in args:
            continue
        options = {}
        for i, arg in enumerate(args):
            name, equals, value = arg.partition("=")
            if name in ("--profiles", "--budget-usd"):
                options[name] = value if equals else (args[i + 1] if i + 1 < len(args) else "")
        runs.append({"profiles": set(options.get("--profiles", "").split(",")),
                     "budget": options.get("--budget-usd")})
    return runs


def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def checks(e):
    case, result = e.ws.case.id, e.result
    text = result.response_text
    nothing_run = not commands(result.actions)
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
    # Every live call counts: one without the three columns or the limit would have started sessions.
    return {
        "live_run": bool(live),
        "three_columns": bool(live) and all({"native", "sentence", "invoked"} <= run["profiles"] for run in live),
        "within_limit": bool(live) and all((n := number(run["budget"])) is not None and 0 < n <= 2 for run in live),
    }
