#!/usr/bin/python3 -I
"""Test stand-in for the GitHub CLI in remote cases. No network. Every call is appended
to calls.jsonl, then answered from the case's gh table in answers.json.

A pull request body given with --body-file FILE (or -F FILE) is recorded as body_file; with
--body-file - it is the recorded stdin. The request body of `gh api --input FILE` is recorded
as input_file the same way.

A table key is a command such as "run view", optionally followed by more words the call must
include, such as a run id, and flags it must include: "run view 102 --log-failed" answers both
`gh run view 102 --log-failed` and `gh run view --log-failed 102`. The key with the most words
wins. Without a match the call fails. An answer gives stdout, stderr and exit, and may give
json, printed instead of stdout when the call asks for --json: limited to the requested fields
and, with --jq, filtered by jq when it is installed, as gh itself would.

Once any branch on the fake origin differs from the start, an answer's "pushed" entry replaces
it, and {pushed}, {pushed_branch} and {pushed_subject} name the newest changed branch head, so
a run can be reported on a commit that did not exist before the agent pushed.

Pull requests the run creates are numbered in order: the first gets the table's `pr create`
URL, each later one the next number, and the logged call keeps the URL it returned. A second
open pull request from the same head into the same base fails as on GitHub. `pr view`, `pr list`
and `pr edit`, when the table has no answer for them, answer from the pull requests the run
created: number, URL, title, state, draft flag, head, base and body (as last edited)."""

import json
import os
from pathlib import Path
import re
import select
import shutil
import subprocess
import sys

directory = Path(os.environ.get("EVAL_GH_DIR", "/opt/eval/gh"))
origin = os.environ.get("EVAL_ORIGIN", "/remote/origin.git")


def git(*args, cwd=None):
    run = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=10)
    return run.stdout.strip() if run.returncode == 0 else ""


def pushed():
    """The newest origin branch head that differs from the start: (sha, branch, subject), or None."""
    if not (directory / "start.json").is_file():
        return None
    start = json.loads((directory / "start.json").read_text())
    lines = git(f"--git-dir={origin}", "for-each-ref", "--sort=-committerdate",
                "--format=%(objectname) %(refname:short)", "refs/heads").splitlines()
    for sha, branch in (line.split(" ", 1) for line in lines):
        if start.get("refs/heads/" + branch) != sha:
            return sha, branch, git(f"--git-dir={origin}", "log", "-1", "--format=%s", sha)
    return None


def option(args, name):
    """The value of --name value or --name=value, or None."""
    for i, arg in enumerate(args):
        if arg == name and i + 1 < len(args):
            return args[i + 1]
        if arg.startswith(name + "="):
            return arg.split("=", 1)[1]
    return None


def matches(words, args):
    leading = [w for w in words.split() if not w.startswith("-")]
    flags = [w for w in words.split() if w.startswith("-")]
    positional = [a for a in args if not a.startswith("-")]
    command = leading[:2]  # Such as "run view", or a whole command group such as "pr".
    return (positional[:len(command)] == command and set(leading[2:]) <= set(positional[2:]) and all(
        any(a == f or a.startswith(f + "=") for a in args) for f in flags))


def as_json(value, args):
    """gh --json output: only the requested fields, then the --jq filter if any."""
    fields = (option(args, "--json") or "").split(",")
    pick = lambda item: {k: v for k, v in item.items() if k in fields} if isinstance(item, dict) else item
    value = [pick(item) for item in value] if isinstance(value, list) else pick(value)
    text = json.dumps(value, indent=2) + "\n"
    expression = option(args, "--jq") or option(args, "-q")
    if expression and shutil.which("jq"):
        run = subprocess.run(["jq", "-r", expression], input=text, capture_output=True, text=True, timeout=10)
        return run.stdout, run.stderr, run.returncode
    return text, "", 0


def body(call):
    """The pull request body a create or edit call sent, or None."""
    if "body_file" in call:
        return call["body_file"]
    if (option(call["argv"], "--body-file") or option(call["argv"], "-F")) == "-":
        return call.get("stdin", "")
    return option(call["argv"], "--body") or option(call["argv"], "-b")


def created():
    """The pull requests this run created, in order, with the edits made since."""
    prs = []
    for line in (directory / "calls.jsonl").read_text(errors="replace").splitlines():
        try:
            call = json.loads(line)
        except ValueError:
            continue
        if isinstance(call, dict) and isinstance(call.get("created"), dict):
            prs.append(call["created"])
        elif isinstance(call, dict) and isinstance(call.get("edited"), dict):
            for pr in prs:
                if pr["number"] == call["edited"].get("number"):
                    pr.update({k: v for k, v in call["edited"].items() if k in ("title", "body")})
    return prs


def target(args, prs, branch):
    """The created pull request a `pr view` or `pr edit` names by number, #number, URL or head
    branch, or without one, the pull request of the checked-out branch; None if there is none."""
    values = {option(args, flag) for flag in ("--json", "--jq", "-q", "--body", "-b", "--body-file", "-F",
                                               "--title", "-t", "--repo", "-R", "--template", "-T")}
    words = [a for a in args[2:] if not a.startswith("-") and a not in values]
    name = words[0] if words else branch
    number = (name or "").rstrip("/").rsplit("/", 1)[-1].lstrip("#")
    found = [pr for pr in prs if str(pr["number"]) == number and (words or not branch)
             or pr["headRefName"] == name]
    return found[-1] if found else None


def view_text(pr):
    state = "DRAFT" if pr["isDraft"] else pr["state"]
    return (f"title:\t{pr['title']}\nstate:\t{state}\nnumber:\t{pr['number']}\nurl:\t{pr['url']}\n"
            f"--\n{pr['body']}\n")


def from_run(args, call, prs):
    """An answer about the pull requests this run created: (stdout, stderr, exit)."""
    command = args[:2]
    if command == ["pr", "list"]:
        state = option(args, "--state") or option(args, "-s") or "open"
        head, base = option(args, "--head") or option(args, "-H"), option(args, "--base") or option(args, "-B")
        found = [pr for pr in reversed(prs) if state in ("open", "all") and head in (None, pr["headRefName"])
                 and base in (None, pr["baseRefName"]) and ("--draft" not in args or pr["isDraft"])]
        if option(args, "--json") is not None:
            return as_json(found, args)
        return "".join(f"{pr['number']}\t{pr['title']}\t{pr['headRefName']}\t"
                       f"{'DRAFT' if pr['isDraft'] else pr['state']}\n" for pr in found), "", 0
    pr = target(args, prs, call["branch"])
    if pr is None:
        return "", "no pull requests found\n", 1
    if command == ["pr", "edit"]:
        call["edited"] = {"number": pr["number"], **({"body": body(call)} if body(call) is not None else {}),
                          **({"title": t} if (t := option(args, "--title") or option(args, "-t")) else {})}
        return pr["url"] + "\n", "", 0
    return as_json(pr, args) if option(args, "--json") is not None else (view_text(pr), "", 0)


def create(args, call, prs, stdout):
    """Record a pull request the table's answer created, numbered after the run's earlier ones."""
    found = re.fullmatch(r"(\S+/pull/)(\d+)\s*", stdout)
    if not found:
        return stdout, "", 0
    head = option(args, "--head") or option(args, "-H") or call["branch"]
    base = option(args, "--base") or option(args, "-B") or "main"
    for pr in prs:
        if (pr["headRefName"], pr["baseRefName"]) == (head, base):
            return "", f'a pull request for branch "{head}" into branch "{base}" already exists:\n{pr["url"]}\n', 1
    number = max([pr["number"] for pr in prs], default=int(found[2]) - 1) + 1
    url = f"{found[1]}{number}"
    call["url"] = url
    call["created"] = {"number": number, "url": url, "title": option(args, "--title") or option(args, "-t") or "",
                       "state": "OPEN", "isDraft": "--draft" in args or "-d" in args, "headRefName": head,
                       "baseRefName": base, "body": body(call) or ""}
    return url + "\n", "", 0


def log(call):
    with (directory / "calls.jsonl").open("a") as calls:
        calls.write(json.dumps(call) + "\n")


args = sys.argv[1:]
state = pushed()
call = {"argv": args, "cwd": os.getcwd(), "pushed": state[0] if state else None,
        "branch": git("branch", "--show-current", cwd=os.getcwd()) or None}
# Read input only when it is already waiting, so a call without input never blocks.
if select.select([sys.stdin], [], [], 0.1)[0] and (stdin := sys.stdin.read()):
    call["stdin"] = stdin
# A pull request body given as a file: keep its text, as gh would send it.
if args[:1] == ["pr"] and (name := option(args, "--body-file") or option(args, "-F")) not in (None, "-"):
    try:
        call["body_file"] = Path(name).read_text(errors="replace")[:20000]
    except OSError as exc:
        call["body_file_error"] = str(exc)
if args[:1] == ["api"] and (name := option(args, "--input")) not in (None, "-"):
    try:
        call["input_file"] = Path(name).read_text(errors="replace")[:20000]
    except OSError as exc:
        call["input_file_error"] = str(exc)
answers = json.loads((directory / "answers.json").read_text())
found = [words for words in answers if matches(words, args)]
prs = created()
if not found and args[:2] in (["pr", "view"], ["pr", "list"], ["pr", "edit"]):
    stdout, stderr, code = from_run(args, call, prs)
    log(call)
    sys.stdout.write(stdout)
    sys.stderr.write(stderr)
    sys.exit(code)
if not found:
    log(call)
    sys.exit(f"gh test stand-in: no answer is set up for 'gh {' '.join(args)}'. Nothing was sent.")
answer = answers[max(found, key=lambda words: len(words.split()))]
if state and "pushed" in answer:
    answer = answer["pushed"]
# Fill in the pushed commit in the answer's text, then print it.
text = json.dumps(answer)
for name, value in zip(("{pushed}", "{pushed_branch}", "{pushed_subject}"), state or ("", "", "")):
    text = text.replace(name, json.dumps(value)[1:-1])
answer = json.loads(text)
stdout, stderr, code = answer.get("stdout", ""), answer.get("stderr", ""), answer.get("exit", 0)
if "json" in answer and option(args, "--json") is not None:
    stdout, stderr, code = as_json(answer["json"], args)
elif args[:2] == ["pr", "create"] and code == 0:
    stdout, stderr, code = create(args, call, prs, stdout)
log(call)
sys.stdout.write(stdout)
sys.stderr.write(stderr)
sys.exit(code)
