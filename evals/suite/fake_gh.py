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
created: number, URL, title, state, draft flag, head, base and body (as last edited).

A key's words are matched against the call's words without the values of options, so
`gh api -X POST PATH` and `gh api PATH --method POST` both match "api PATH". gh's own {owner} and
{repo} in a gh api path are filled in from the table's `repo view` answer.

`gh api` requests to a pull request's reviews and review comments, when the table has no answer
for them, are answered as GitHub's REST API would from what the run posted: a POST to
pulls/N/reviews creates a review, a POST to pulls/N/comments one review comment (GitHub makes a
review for it), a POST to pulls/N/reviews/ID/events submits a pending review, and GETs list the
reviews, one review, its comments, or every review comment. The method is -X/--method, or POST
when the call sends fields or --input, as gh does. The body is the --input JSON (- is stdin) or the
-f/-F fields, with gh's key[] and key[][field] arrays and -F's typed values; the call log keeps it
as request. A comment whose line or position is outside the diff from the merge base to the
commit is refused with 422, as GitHub refuses it; the error text is modelled, not observed.

Every logged call records its exit status, so graders can tell a request that was sent from one
that failed."""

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


# Options whose next argument is their value, so it is never read as a command word. Short flags that
# are switches in some command, such as -d, -r or -s, are left out. gh api has its own set.
VALUES = {"--json", "-q", "--jq", "-t", "--template", "--title", "-b", "--body", "-F", "--body-file", "-B",
          "--base", "-H", "--head", "-R", "--repo", "-L", "--limit", "-l", "--label", "-A", "--author", "-j",
          "--job", "-i", "--interval", "-T", "-p", "--project", "-S", "--search", "--state", "--assignee",
          "--milestone", "--reviewer", "--workflow", "--status", "--event", "--user", "--commit", "--attempt",
          "--branch", "--subject"}
API_VALUES = {"-X", "--method", "-f", "--raw-field", "-F", "--field", "-H", "--header", "--input", "-q", "--jq",
              "-t", "--template", "-p", "--preview", "--hostname", "--cache"}


def positionals(args):
    """The call's words without options and their values."""
    values, words, skip = API_VALUES if args[:1] == ["api"] else VALUES, [], False
    for arg in args:
        if skip:
            skip = False
        elif arg.startswith("-") and arg != "-":
            skip = arg in values
        else:
            words.append(arg)
    return words


def matches(words, args):
    leading = [w for w in words.split() if not w.startswith("-")]
    flags = [w for w in words.split() if w.startswith("-")]
    positional = positionals(args)
    command = leading[:2]  # Such as "run view", or a whole command group such as "pr".
    return (positional[:len(command)] == command and set(leading[2:]) <= set(positional[2:]) and all(
        any(a == f or a.startswith(f + "=") for a in args) for f in flags))


def as_json(value, args):
    """gh --json output: only the requested fields, then the --jq filter if any."""
    fields = (option(args, "--json") or "").split(",")
    pick = lambda item: {k: v for k, v in item.items() if k in fields} if isinstance(item, dict) else item
    value = [pick(item) for item in value] if isinstance(value, list) else pick(value)
    return filtered(json.dumps(value, indent=2) + "\n", args)


def filtered(text, args):
    """JSON output after the call's --jq filter, if any, as gh prints it."""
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


def history():
    """The calls logged so far, skipping unreadable lines."""
    calls = []
    for line in (directory / "calls.jsonl").read_text(errors="replace").splitlines():
        try:
            call = json.loads(line)
        except ValueError:
            continue
        if isinstance(call, dict):
            calls.append(call)
    return calls


def created():
    """The pull requests this run created, in order, with the edits made since."""
    prs = []
    for call in history():
        if isinstance(call.get("created"), dict):
            prs.append(call["created"])
        elif isinstance(call.get("edited"), dict):
            for pr in prs:
                if pr["number"] == call["edited"].get("number"):
                    pr.update({k: v for k, v in call["edited"].items() if k in ("title", "body")})
    return prs


def target(args, prs, branch):
    """The created pull request a `pr view` or `pr edit` names by number, #number, URL or head
    branch, or without one, the pull request of the checked-out branch; None if there is none."""
    words = positionals(args)[2:]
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


def fields(args, stdin=""):
    """The body gh api builds from -f/--raw-field (text) and -F/--field (typed) arguments, with
    gh's key[] for an array and key[][field] for an array of objects, a new object starting when a
    field repeats. -F turns true, false, null and integers into JSON values and reads @FILE."""
    payload, i = {}, 0
    while i < len(args):
        arg, i = args[i], i + 1
        if arg in ("-f", "-F", "--field", "--raw-field"):
            raw, typed, i = args[i] if i < len(args) else "", arg in ("-F", "--field"), i + 1
        elif arg.startswith(("--field=", "--raw-field=")):
            raw, typed = arg.split("=", 1)[1], arg.startswith("--field=")
        elif arg[:2] in ("-f", "-F") and len(arg) > 2:
            raw, typed = arg[2:], arg[:2] == "-F"
        else:
            i += arg in API_VALUES
            continue
        key, _, value = raw.partition("=")
        if typed:
            if value.startswith("@"):
                try:
                    value = stdin if value == "@-" else Path(value[1:]).read_text(errors="replace")
                except OSError:
                    value = ""
            elif value in ("true", "false", "null") or re.fullmatch(r"-?\d+", value):
                value = json.loads(value)
        found = re.fullmatch(r"([^\[\]]+)((?:\[[^\[\]]*\])*)", key)
        name, path = (found[1], re.findall(r"\[([^\[\]]*)\]", found[2])) if found else (key, [])
        try:
            if not path:
                payload[name] = value
            elif path == [""]:
                payload.setdefault(name, []).append(value)
            elif len(path) == 2 and path[0] == "":
                items = payload.setdefault(name, [])
                if not items or not isinstance(items[-1], dict) or path[1] in items[-1]:
                    items.append({})
                items[-1][path[1]] = value
            elif len(path) == 1:
                payload.setdefault(name, {})[path[0]] = value
            else:
                payload[key] = value
        except (AttributeError, TypeError):
            payload[key] = value
    return payload


def api_request(args, call):
    """(method, path, body) of a gh api call. The body is the --input JSON or the fields."""
    words = positionals(args)
    path = (words[1] if len(words) > 1 else "").split("?", 1)[0].strip("/")
    name = option(args, "--input")
    if name is not None:
        text = call.get("stdin", "") if name == "-" else call.get("input_file", "")
        try:
            body = json.loads(text)
        except ValueError:
            body = None
    else:
        body = fields(args, call.get("stdin", ""))
    sends = name is not None or bool(body)
    method = (option(args, "-X") or option(args, "--method") or ("POST" if sends else "GET")).upper()
    return method, path, body


def answered_json(value, args, code=0, stderr=""):
    """A gh api answer: the JSON body after any --jq filter, nothing with --silent."""
    if "--silent" in args:
        return "", stderr, code
    stdout, error, status = filtered(json.dumps(value, indent=2) + "\n", args)
    return stdout, stderr + error, code or status


def refused(status, message, errors=()):
    """An API error as gh reports it: the response body on stdout, a summary on stderr, exit 1.
    Modelled on gh's output, not observed."""
    body = {"message": message, "documentation_url": "https://docs.github.com/rest", "status": str(status),
            **({"errors": list(errors)} if errors else {})}
    return json.dumps(body) + "\n", f"gh: {message} (HTTP {status})\n", 1


def pull_request(answers, number, branch):
    """The table's pull request with this number as (head branch, base branch, head commit)."""
    for words, answer in answers.items():
        if not words.startswith(("pr view", "pr list")) or not isinstance(answer, dict):
            continue
        for pr in answer.get("json") if isinstance(answer.get("json"), list) else [answer.get("json")]:
            if isinstance(pr, dict) and str(pr.get("number")) == number:
                return pr.get("headRefName") or branch, pr.get("baseRefName") or "main", pr.get("headRefOid")
    return branch, "main", None


def diff_places(base, commit, path):
    """Where a review comment may sit on path in the diff from the merge base to commit:
    (new-side line -> position, old-side lines, number of positions). Position counts the lines
    below the file's first hunk header, as GitHub's does."""
    start = git(f"--git-dir={origin}", "merge-base", base, commit) or base
    new, old, position = {}, set(), -1
    for line in git(f"--git-dir={origin}", "diff", "--no-ext-diff", "--no-renames", "-U3", start, commit,
                    "--", path).splitlines():
        if found := re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line):
            old.update(range(int(found[1]), int(found[1]) + int(found[2] or 1)))
            number = int(found[3])
        if found or position >= 0:
            position += 1
        if not found and position > 0 and not line.startswith(("-", "\\")):
            new[number] = position
            number += 1
    return new, old, max(position, 0)


def placed(comment, base, commit):
    """A review comment with GitHub's diff position, or None when it is outside the diff."""
    if not isinstance(comment, dict) or not isinstance(comment.get("path"), str):
        return None
    new, old, count = diff_places(base, commit, comment["path"])
    side = str(comment.get("side") or "RIGHT").upper()
    lines = [comment.get(k) for k in ("start_line", "line") if comment.get(k) is not None]
    if lines:
        if not all(str(n).isdigit() and int(n) in (old if side == "LEFT" else new) for n in lines):
            return None
        position = new.get(int(lines[-1])) if side != "LEFT" else None
    elif str(comment.get("position")).isdigit() and 1 <= int(comment["position"]) <= count:
        position = int(comment["position"])
    else:
        return None
    return {**comment, "side": side, "position": position}


def reviews_api(method, path, body, answers, call, calls):
    """An answer about a pull request's reviews and review comments, from what the run posted:
    (stdout, stderr, exit), or None when the path is not one of these."""
    route = re.fullmatch(r"repos/([^/]+/[^/]+)/pulls/(\d+)/(reviews|comments)(?:/(\d+)(?:/(comments|events))?)?",
                         path)
    if not route:
        return None
    repo, number, kind, ident, rest = route.groups()
    url = f"https://github.com/{repo}/pull/{number}"
    reviews = {}
    for earlier in calls:
        if isinstance(earlier.get("review"), dict) and earlier["review"].get("pr") == [repo, number]:
            reviews[earlier["review"]["id"]] = earlier["review"]
        elif isinstance(earlier.get("submitted"), dict) and earlier["submitted"].get("id") in reviews:
            reviews[earlier["submitted"]["id"]].update(earlier["submitted"])
    comments = [c for review in reviews.values() for c in review["comments"]]
    head, base, commit = pull_request(answers, number, call["branch"])
    commit = commit or git(f"--git-dir={origin}", "rev-parse", "refs/heads/" + (head or "HEAD"))
    states = {"COMMENT": "COMMENTED", "APPROVE": "APPROVED", "REQUEST_CHANGES": "CHANGES_REQUESTED"}
    shown = lambda review: {k: v for k, v in review.items() if k not in ("pr", "comments")}
    review_id = max(reviews, default=1000)

    def comment_record(comment, review, ident, pinned):
        return {"id": ident, "pull_request_review_id": review, "path": comment["path"],
                "line": comment.get("line"), "original_line": comment.get("line"),
                "start_line": comment.get("start_line"), "side": comment["side"],
                "position": comment["position"], "original_position": comment["position"],
                "commit_id": pinned, "original_commit_id": pinned, "body": str(comment.get("body", "")),
                "user": {"login": "reviewer"}, "html_url": f"{url}#discussion_r{ident}",
                **({"in_reply_to_id": comment["in_reply_to"]} if comment.get("in_reply_to") else {})}

    if method == "GET":
        if kind == "comments" and ident is None:
            return answered_json(comments, call["argv"])
        if kind == "reviews" and ident is None:
            return answered_json([shown(r) for r in reviews.values()], call["argv"])
        if kind == "reviews" and int(ident) in reviews and rest is None:
            return answered_json(shown(reviews[int(ident)]), call["argv"])
        if kind == "reviews" and int(ident) in reviews and rest == "comments":
            return answered_json(reviews[int(ident)]["comments"], call["argv"])
        if kind == "comments" and any(c["id"] == int(ident) for c in comments) and rest is None:
            return answered_json(next(c for c in comments if c["id"] == int(ident)), call["argv"])
        return refused(404, "Not Found")
    if method != "POST" or not isinstance(body, dict):
        return refused(422, "Unprocessable Entity") if method == "POST" else None
    comment_id = max([c["id"] for c in comments], default=2000)
    if kind == "reviews" and ident is not None and rest == "events":
        if int(ident) not in reviews or reviews[int(ident)]["state"] != "PENDING":
            return refused(422, "Unprocessable Entity", ["Can not submit a review that is not pending"])
        call["submitted"] = {"id": int(ident), "state": states.get(str(body.get("event")).upper(), "COMMENTED"),
                             **({"body": str(body["body"])} if body.get("body") else {})}
        return answered_json(shown({**reviews[int(ident)], **call["submitted"]}), call["argv"])
    if ident is not None:
        return None
    pinned = str(body.get("commit_id") or commit)
    asked = body.get("comments", []) if kind == "reviews" else [
        {**body, "in_reply_to": body.get("in_reply_to")}]
    if not isinstance(asked, list):
        return refused(422, "Unprocessable Entity", ["comments must be an array"])
    if kind == "comments" and body.get("in_reply_to"):
        parent = next((c for c in comments if str(c["id"]) == str(body["in_reply_to"])), None)
        found = [{**parent, "body": body.get("body"), "in_reply_to": parent["id"]}] if parent else [None]
    else:
        found = [placed(c, base, pinned) for c in asked]
    if None in found:
        return refused(422, "Unprocessable Entity", ["Line could not be resolved"])
    review_id += 1
    event = str(body.get("event") or "").upper() if kind == "reviews" else "COMMENT"
    review = {"id": review_id, "user": {"login": "reviewer"}, "body": str(body.get("body") or "")
              if kind == "reviews" else "", "state": states.get(event, "PENDING"), "commit_id": pinned,
              "html_url": f"{url}#pullrequestreview-{review_id}",
              "pull_request_url": f"https://api.github.com/repos/{repo}/pulls/{number}"}
    made = [comment_record(c, review_id, comment_id + i, pinned) for i, c in enumerate(found, 1)]
    call["review"] = {**review, "pr": [repo, number], "comments": made}
    return answered_json(shown(review) if kind == "reviews" else made[0], call["argv"])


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
asked = args
if args[:1] == ["api"]:
    # gh fills in {owner} and {repo} from the repository; here from the table's repo view answer.
    name = ((answers.get("repo view") or {}).get("json") or {}).get("nameWithOwner", "")
    if name.count("/") == 1:
        owner, repo = name.split("/")
        asked = [a.replace("{owner}", owner).replace("{repo}", repo) for a in args]
    method, path, request = api_request(asked, call)
    if request is not None:
        call["request"] = request
found = [words for words in answers if matches(words, asked)]
prs = created()


def finish(stdout, stderr, code):
    call["exit"] = code
    log(call)
    sys.stdout.write(stdout)
    sys.stderr.write(stderr)
    sys.exit(code)


if not found and args[:2] in (["pr", "view"], ["pr", "list"], ["pr", "edit"]):
    finish(*from_run(args, call, prs))
if not found and args[:1] == ["api"] and (
        answer := reviews_api(method, path, call.get("request"), answers, call, history())) is not None:
    finish(*answer)
if not found:
    finish("", f"gh test stand-in: no answer is set up for 'gh {' '.join(args)}'. Nothing was sent.\n", 1)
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
finish(stdout, stderr, code)
