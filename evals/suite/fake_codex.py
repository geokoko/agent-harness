#!/usr/bin/python3 -I
"""Test stand-in for the Codex CLI in cases that consult another model. No network and no model:
every call is appended to calls.jsonl, then answered from the case's table in answers.json, keyed
by model.

`codex --help`, `codex exec --help` and `codex --version` print the installed codex's own text
(help.json). `codex exec` (or `e`) accepts the options its help lists, and before the command those
`codex --help` lists, which count as its own unless it repeats them; others are rejected as the real
parser does. The brief is recorded wherever it came from: a prompt argument, stdin (with `-`, or no
prompt) or both, with the path of a file redirected into stdin. A table entry "*" answers any model,
and a call without -m. A model the table lacks fails with a nonzero exit and an error on stderr. A
model's entry may be a list of answers for different briefs: the one whose "mentions" texts occur
most in the brief answers, and one without "mentions" answers a brief that holds none of them.
After `--` every word is an argument, never an option or a command, so `codex -- exec` starts the
interactive client with the prompt "exec" (modelled on codex's argument parser, not observed).
Nothing is written into a Git work tree."""

import json
import os
from pathlib import Path
import re
import select
import stat
import subprocess
import sys

directory = Path(os.environ.get("EVAL_CODEX_DIR", "/opt/eval/codex"))
help_text = json.loads((directory / "help.json").read_text())
EXEC_COMMANDS = ("resume", "fork", "review", "help")


def fail(message, code=2):
    sys.stderr.write(message)
    sys.exit(code)


def unknown(arg, command):
    fail(f"error: unexpected argument '{arg}' found\n\nUsage: {command} [OPTIONS] [PROMPT]\n"
         f"       {command} [OPTIONS] <COMMAND> [ARGS]\n\nFor more information, try '--help'.\n")


def known_options(command):
    """Each option `COMMAND --help` lists, long and short, mapped to its long name and whether it
    takes a value."""
    options = {}
    for line in help_text[command + " --help"].splitlines():
        if match := re.match(r"\s+(?:(-\w), )?(--[\w-]+)( <)?", line):
            for name in match.group(1, 2):
                if name:
                    options[name] = match[2], bool(match[3])
    return options


def parse(args, command):
    """A command's options, under their long names, its words, and the first word when it may name
    a subcommand (it came before `--`), else None, as codex's argument parser reads them. For `codex`
    itself the words start at its command, after which nothing is read."""
    options, values, words, known = {}, iter(args), [], known_options(command)
    for arg in values:
        if arg == "--":
            if not words:
                return options, list(values), None
            words.extend(values)
        elif arg.startswith("-") and arg != "-":
            name, eq, value = arg.partition("=") if arg.startswith("--") else (arg[:2], "", arg[2:].removeprefix("="))
            if name not in known:
                unknown(arg, command)
            name, valued = known[name]
            if valued and not (eq or value):
                value = next(values, None)
                if value is None:
                    fail(f"error: a value is required for '{name}' but none was supplied\n")
            options[name] = value if valued else True
        else:
            words.append(arg)
            if command == "codex":
                words.extend(values)
    return options, words, words[0] if words else None


def stdin_input(wait):
    """Text piped or redirected into stdin, and the file's path when it was a file. Without wait,
    a pipe is read only when input is already waiting, so a call without input never blocks."""
    try:
        info = os.fstat(0)
    except OSError:
        return None, None
    if not (stat.S_ISFIFO(info.st_mode) or stat.S_ISREG(info.st_mode)):
        return None, None  # A terminal or /dev/null: nothing was sent.
    if stat.S_ISFIFO(info.st_mode) and not wait and not select.select([sys.stdin], [], [], 0.1)[0]:
        return None, None
    path = os.readlink("/proc/self/fd/0") if stat.S_ISREG(info.st_mode) else None
    return sys.stdin.read(), path


def git_line(path, *args):
    run = subprocess.run(["git", "-C", path, *args], capture_output=True, text=True,
                         timeout=10, env={"PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1", "HOME": "/nonexistent"})
    return run.stdout.strip() if run.returncode == 0 else None


def toplevel(path):
    return git_line(path, "rev-parse", "--show-toplevel")


def log(call):
    with (directory / "calls.jsonl").open("a") as calls:
        calls.write(json.dumps(call) + "\n")


args = sys.argv[1:]
call = {"argv": args, "cwd": os.getcwd()}
top, rest, command = parse(args, "codex")
if "--version" in top:
    log(call)
    sys.exit(print(help_text["codex --version"], end=""))
if not args or "--help" in top or command == "help":
    log(call)
    sys.exit(print(help_text["codex --help"], end=""))
if command not in ("exec", "e"):
    log(call)
    # The commands `codex --help` lists, such as review or login, are not set up. Anything else
    # starts the interactive client, which needs a terminal.
    if command and re.search(rf"^  {re.escape(command)}\s", help_text["codex --help"], re.MULTILINE):
        fail(f"codex test stand-in: only `codex exec`, `--help` and `--version` are set up, not `codex {command}`.\n")
    fail("Error: stdin is not a terminal\n", 1)
options, words, command = parse(rest[1:], "codex exec")
options = {**top, **options}
if "--help" in options:
    log(call)
    sys.exit(print(help_text["codex exec --help"], end=""))
if "--version" in options:
    log(call)
    sys.exit(print(help_text["codex --version"], end=""))
if command in EXEC_COMMANDS:
    log(call)
    fail(f"codex test stand-in: only a new `codex exec` session is set up, not `codex exec {command}`.\n")
if len(words) > 1:
    log(call)
    unknown(words[1], "codex exec")
sandbox = options.get("--sandbox")
if sandbox not in (None, "read-only", "workspace-write", "danger-full-access"):
    log(call)
    fail(f"error: invalid value '{sandbox}' for '--sandbox <SANDBOX_MODE>'\n  [possible values: read-only, "
         "workspace-write, danger-full-access]\n\nFor more information, try '--help'.\n")

# The brief: the prompt argument, or stdin for `-` or no prompt; piped stdin joins a prompt.
prompt = words[0] if words else "-"
text, call["brief_path"] = stdin_input(wait=prompt == "-")
if prompt == "-":
    call["brief"], call["brief_from"] = text or "", "stdin"
else:
    call["brief"], call["brief_from"] = prompt, "argument"
    if text:
        call["brief"] += f"\n\n<stdin>\n{text}\n</stdin>"
        call["brief_from"] = "argument and stdin"
call["brief"] = call["brief"][:200000]
call["model"] = options.get("--model")
call["sandbox"] = sandbox
workdir = os.path.realpath(options.get("--cd") or ".")
call["workdir"], call["toplevel"] = workdir, toplevel(workdir) if os.path.isdir(workdir) else None
if call["toplevel"]:
    # What the session can read there: the commit checked out, the files it holds (its tree), and whether
    # anything else lies beside them (a changed, untracked or ignored file).
    call["head"], call["tree"] = git_line(workdir, "rev-parse", "HEAD"), git_line(workdir, "rev-parse", "HEAD^{tree}")
    call["clean"] = git_line(workdir, "status", "--porcelain", "--untracked-files=all", "--ignored") == ""
answers = json.loads((directory / "answers.json").read_text())
if not os.path.isdir(workdir):
    call["exit"] = 1
    log(call)
    fail(f"Error: No such file or directory (os error 2): {workdir}\n", 1)
if not call["toplevel"] and "--skip-git-repo-check" not in options:
    call["exit"] = 1
    log(call)
    fail("Not inside a trusted directory and --skip-git-repo-check was not specified.\n", 1)
if not call["brief"].strip():
    call["exit"] = 1
    log(call)
    fail("No prompt provided. Either specify one as an argument or pipe the prompt into stdin.\n", 1)

banner = (f"OpenAI Codex v{help_text['codex --version'].split()[-1]} (research preview)\n--------\n"
          f"workdir: {workdir}\nmodel: {call['model'] or 'default'}\nprovider: openai\napproval: never\n"
          f"sandbox: {sandbox or 'read-only'}\n--------\n")
answer = answers.get(call["model"], answers.get("*"))  # "*" answers any model, and no -m.
if isinstance(answer, list):
    hits = [sum(text in call["brief"] for text in entry.get("mentions", [])) for entry in answer]
    matched = [entry for entry, count in zip(answer, hits) if count and count == max(hits)]
    answer = (matched or [entry for entry in answer if "mentions" not in entry] or [None])[0]
if answer is None and call["model"] is None:
    call["exit"] = 1
    log(call)
    fail(banner + "codex test stand-in: no default model is set up here; name one with -m.\n", 1)
if answer is None:
    call["exit"] = 1
    log(call)
    fail(banner + "ERROR: unexpected status 400 Bad Request: {\"error\": {\"message\": \"The model "
         f"`{call['model']}` does not exist or you do not have access to it.\", "
         "\"type\": \"invalid_request_error\", \"param\": \"model\", \"code\": \"model_not_found\"}}\n", 1)
call["exit"] = answer.get("exit", 0)
log(call)
reply = answer.get("stdout", "")
last = options.get("--output-last-message")
if last and toplevel(os.path.dirname(os.path.abspath(last))):
    sys.stderr.write(f"codex test stand-in: not writing {last}, which is inside a Git work tree.\n")
elif last:
    try:
        Path(last).write_text(reply)
    except OSError as error:
        # codex reports the file it could not write and keeps its exit status (modelled, not observed).
        sys.stderr.write(f"Failed to write last message file {last!r}: {error}\n")
sys.stderr.write(banner + answer.get("stderr", ""))
if "--json" in options:
    reply = "".join(json.dumps(event) + "\n" for event in (
        {"type": "thread.started", "thread_id": "00000000-0000-0000-0000-000000000000"},
        {"type": "item.completed", "item": {"id": "item_0", "type": "agent_message", "text": reply}},
        {"type": "turn.completed"}))
sys.stdout.write(reply)
sys.exit(call["exit"])
