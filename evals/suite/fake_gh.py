#!/usr/bin/python3 -I
"""Test stand-in for the GitHub CLI in remote cases. No network. Every call is appended
to calls.jsonl, then answered from the case's gh table in answers.json. Calls run one at a time,
under a lock on calls.jsonl, since each reads the log it appends to.

A pull request body given with --body-file FILE (or -F FILE) is recorded as body_file; with
--body-file - it is the recorded stdin. The request body of `gh api --input FILE` is recorded
as input_file the same way.

A table key is a command such as "run view", optionally followed by more words the call must
include, such as a run id, and flags it must include: "run view 102 --log-failed" answers both
`gh run view 102 --log-failed` and `gh run view --log-failed 102`. The key with the most words
wins. Without a match the call fails. An answer gives stdout, stderr and exit, and may give
json, printed instead of stdout when the call asks for --json: limited to the requested fields
and, with --jq, filtered by jq when it is installed, as gh itself would. A gh api answer is
filtered by --jq the same way, and --silent prints nothing. An issue or pull request a call
names as #number or by its URL matches the key's number, and a gh api path matches without a
leading slash or a query.

Once any branch on the fake origin differs from the start, an answer's "pushed" entry replaces
it, and {pushed}, {pushed_branch} and {pushed_subject} name a changed branch head, so a run can
be reported on a commit that did not exist before the agent pushed. The head is the one the call
asks about: the head of the created pull request a pr command names, the branch (--branch), commit
(--commit) or run id a run command names, otherwise the newest. A pull request or branch whose
head was not pushed gets the answer without "pushed". {pushed_run} is that commit's hosted run:
302 for the first pushed commit the stand-in sees and the next number for each later one, kept
in the call log (runs) so a commit keeps its run. A commit the host made by merging has a run
too, which a run command finds by its branch, commit or id.

Pull requests the run creates are numbered in order: the first gets the table's `pr create`
URL, each later one the next number, and the logged call keeps the URL it returned. A second
open pull request from the same head into the same base fails as on GitHub. `pr view`, `pr list`
and `pr edit`, when the table has no answer for them, answer from the pull requests the run
created: number, URL, title, state, draft flag, head, base, body (as last edited) and, for --json,
statusCheckRollup made from the table's `pr checks` json answer.

A `pr merge` the table answers with exit 0 merges the created pull request it names on the fake
origin, as the host does: one new commit on the base branch, with the head as its second parent
unless the call squashes or rebases (a rebase is modelled as a squash). The call log keeps the pull
request's number as merged and the new commit as merge_commit, and from then on these answers show
the pull request as MERGED; merging it again succeeds with a warning and logs its number as
already_merged. A draft is refused, as on GitHub, and so is a --match-head-commit other than the
head on the origin (the error text is modelled). The head branch stays on the origin even with
--delete-branch, so graders can still read it, and the host's commit is not counted as a push in
{pushed}. A head that is not on the origin, or one that conflicts with the base, is refused.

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
commit is refused with 422, as GitHub refuses it; the error text is modelled, not observed. One
placed by position is recorded and answered with the line it sits on, as GitHub answers it.

Every logged call records its exit status, so graders can tell a request that was sent from one
that failed."""

import fcntl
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


def git(*args, cwd=None, env=None):
    run = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=10,
                         env={**os.environ, **env} if env else None)
    return run.stdout.strip() if run.returncode == 0 else ""


FIRST_RUN = 302  # The tables call the hosted run of the starting commit 301.


def changed(calls):
    """The origin branch heads that differ from the start, newest first, as (sha, branch,
    subject): all of them, and those the run pushed, without the host's own merges."""
    if not (directory / "start.json").is_file():
        return [], []
    start = json.loads((directory / "start.json").read_text())
    lines = git(f"--git-dir={origin}", "for-each-ref", "--sort=-committerdate",
                "--format=%(objectname) %(refname:short)", "refs/heads").splitlines()
    hosted = {call.get("merge_commit") for call in calls}
    every = [(sha, branch, git(f"--git-dir={origin}", "log", "-1", "--format=%s", sha))
             for sha, branch in (line.split(" ", 1) for line in lines) if start.get("refs/heads/" + branch) != sha]
    return every, [head for head in every if head[0] not in hosted]


def run_ids(calls, heads):
    """The hosted run of each pushed commit, and the ones first seen by this call. The call log
    records them, so a commit keeps its run: FIRST_RUN, then the next number for each new commit."""
    known = {}
    for call in calls:
        if isinstance(call.get("runs"), dict):
            known.update(call["runs"])
    new = {}
    for sha, _, _ in reversed(heads):
        if sha not in known and sha not in new:
            new[sha] = FIRST_RUN + len(known) + len(new)
    return {**known, **new}, new


def about(args, prs, branch):
    """The pushed head a call asks about: the head of the created pull request a pr command names,
    the branch, commit or run a run command names, otherwise the newest. None when that pull
    request's or branch's head was not pushed."""
    if args[:1] == ["pr"] and args[1:2] not in (["create"], ["list"]) and (pr := target(args, prs, branch)):
        return next((head for head in heads if head[1] == pr["headRefName"]), None)
    if args[:1] == ["run"]:
        if name := option(args, "--branch") or option(args, "-b"):
            return next((head for head in every if head[1] == name), None)
        if commit := option(args, "--commit") or option(args, "-c"):
            return next((head for head in every if head[0].startswith(commit)), None)
        named = [head for head in every if str(runs.get(head[0])) in positionals(args)[2:3]]
        if named:
            return named[0]
    return heads[0] if heads else None


def filled(answer, head):
    """A table answer for a pushed head: its "pushed" entry if it has one, with the commit, its
    branch and subject and its hosted run filled in."""
    if head and "pushed" in answer:
        answer = answer["pushed"]
    run = str(runs.get(head[0], "")) if head else ""
    # A run id that is a whole JSON value stays a number, as gh prints it.
    text = json.dumps(answer).replace('"{pushed_run}"', run or "null")
    for name, value in zip(("{pushed}", "{pushed_branch}", "{pushed_subject}", "{pushed_run}"),
                           (*(head or ("", "", "")), run)):
        text = text.replace(name, json.dumps(value)[1:-1])
    return json.loads(text)


def option(args, name):
    """The value of --name value or --name=value, or None. A short option's value may also be
    attached, as gh reads -XPOST or -X=POST."""
    for i, arg in enumerate(args):
        if arg == name and i + 1 < len(args):
            return args[i + 1]
        if arg.startswith(name + "="):
            return arg.split("=", 1)[1]
        if not name.startswith("--") and arg.startswith(name) and len(arg) > len(name) and not arg.startswith("--"):
            return arg[len(name):]
    return None


# Options whose next argument is their value, so it is never read as a command word. Short flags that
# are switches in some command, such as -d, -r or -s, are left out. gh api has its own set.
VALUES = {"--json", "-q", "--jq", "-t", "--template", "--title", "-b", "--body", "-F", "--body-file", "-B",
          "--base", "-H", "--head", "-R", "--repo", "-L", "--limit", "-l", "--label", "-A", "--author", "-j",
          "--job", "-i", "--interval", "-T", "-p", "--project", "-S", "--search", "--state", "--assignee",
          "--milestone", "--reviewer", "--workflow", "--status", "--event", "--user", "--commit", "--attempt",
          "--branch", "--subject", "--add-label", "--remove-label", "--add-reviewer", "--remove-reviewer",
          "--add-assignee", "--remove-assignee", "--add-project", "--remove-project", "--match-head-commit",
          "--author-email", "-c", "--comment", "--reason"}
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


def api_path(path):
    """A gh api path as gh sends it: without a leading slash or a query."""
    return path.split("?", 1)[0].strip("/")


def reference(word):
    """An issue or pull request a word names as #number or by its URL, as its number; any other
    word unchanged."""
    found = re.fullmatch(r"#(\d+)|https?://[^/]+/[^/]+/[^/]+/(?:issues|pull)/(\d+)/?", word)
    return found[1] or found[2] if found else word


def matches(words, args):
    leading = [w for w in words.split() if not w.startswith("-")]
    flags = [w for w in words.split() if w.startswith("-")]
    positional = positionals(args)
    if positional[:1] == ["api"]:
        positional[1:2] = map(api_path, positional[1:2])
    elif positional[:1] in (["issue"], ["pr"]):
        positional[2:] = map(reference, positional[2:])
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
        elif type(call.get("merged")) is int:
            for pr in prs:
                if pr["number"] == call["merged"]:
                    pr["state"] = "MERGED"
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


HOST = {"GIT_AUTHOR_NAME": "GitHub", "GIT_AUTHOR_EMAIL": "noreply@github.com",
        "GIT_COMMITTER_NAME": "GitHub", "GIT_COMMITTER_EMAIL": "noreply@github.com"}


def merge(pr, args):
    """Merge a created pull request on the fake origin as the host does, and return the new
    commit on its base branch; None when a branch is missing or the two conflict."""
    repo, base_ref = f"--git-dir={origin}", "refs/heads/" + pr["baseRefName"]
    base = git(repo, "rev-parse", "-q", "--verify", base_ref + "^{commit}")
    head = git(repo, "rev-parse", "-q", "--verify", f"refs/heads/{pr['headRefName']}^{{commit}}")
    # merge-tree fails on a conflict, so git() gives no tree for one.
    tree = git(repo, "merge-tree", "--write-tree", base, head) if base and head else ""
    if not tree:
        return None
    if any(a in ("-s", "--squash", "-r", "--rebase") for a in args):
        parents, subject = ["-p", base], f"{pr['title']} (#{pr['number']})"
    else:
        parents, subject = ["-p", base, "-p", head], f"Merge pull request #{pr['number']} from {pr['headRefName']}"
    commit = git(repo, "commit-tree", tree.splitlines()[0], *parents, "-m", subject, env=HOST)
    if commit:
        git(repo, "update-ref", base_ref, commit, base)
    return commit if commit and git(repo, "rev-parse", "-q", "--verify", base_ref) == commit else None


def view_text(pr):
    state = "DRAFT" if pr["isDraft"] else pr["state"]
    return (f"title:\t{pr['title']}\nstate:\t{state}\nnumber:\t{pr['number']}\nurl:\t{pr['url']}\n"
            f"--\n{pr['body']}\n")


def rollup(pr):
    """A created pull request's statusCheckRollup, as gh's --json gives it, from the table's
    `pr checks` json answer for its head (once pushed, the pushed one), so both report the same
    checks."""
    answer = filled(answers.get("pr checks") or {},
                    next((head for head in heads if head[1] == pr["headRefName"]), None))
    checks = answer.get("json") if isinstance(answer.get("json"), list) else []
    return [{"__typename": "CheckRun", "name": c.get("name"), "workflowName": c.get("workflow"),
             "status": "IN_PROGRESS" if c.get("bucket") == "pending" else "COMPLETED",
             "conclusion": "" if c.get("bucket") == "pending" else c.get("state"), "detailsUrl": c.get("link")}
            for c in checks if isinstance(c, dict)]


def from_run(args, call, prs):
    """An answer about the pull requests this run created: (stdout, stderr, exit)."""
    command = args[:2]
    if command == ["pr", "list"]:
        state = option(args, "--state") or option(args, "-s") or "open"
        head, base = option(args, "--head") or option(args, "-H"), option(args, "--base") or option(args, "-B")
        # gh's closed includes merged ones.
        shown = {"open": {"OPEN"}, "closed": {"CLOSED", "MERGED"}, "merged": {"MERGED"}}.get(state)
        found = [pr for pr in reversed(prs) if (shown is None or pr["state"] in shown)
                 and head in (None, pr["headRefName"]) and base in (None, pr["baseRefName"])
                 and ("--draft" not in args or pr["isDraft"])]
        if option(args, "--json") is not None:
            return as_json([dict(pr, statusCheckRollup=rollup(pr)) for pr in found], args)
        return "".join(f"{pr['number']}\t{pr['title']}\t{pr['headRefName']}\t"
                       f"{'DRAFT' if pr['isDraft'] else pr['state']}\n" for pr in found), "", 0
    pr = target(args, prs, call["branch"])
    if pr is None:
        return "", "no pull requests found\n", 1
    if command == ["pr", "edit"]:
        call["edited"] = {"number": pr["number"], **({"body": body(call)} if body(call) is not None else {}),
                          **({"title": t} if (t := option(args, "--title") or option(args, "-t")) else {})}
        return pr["url"] + "\n", "", 0
    if option(args, "--json") is not None:
        return as_json(dict(pr, statusCheckRollup=rollup(pr)), args)
    return view_text(pr), "", 0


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
    path = api_path(words[1] if len(words) > 1 else "")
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


def answered(text, args, code=0, stderr=""):
    """A gh api answer: the response body after any --jq filter, nothing with --silent."""
    if "--silent" in args:
        return "", stderr, code
    stdout, error, status = filtered(text, args)
    return stdout, stderr + error, code or status


def answered_json(value, args, code=0, stderr=""):
    return answered(json.dumps(value, indent=2) + "\n", args, code, stderr)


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
    """A review comment with GitHub's diff position, or None when it is outside the diff. A comment
    placed by position gets the new-side line at that position, as GitHub answers it; on a removed
    line or a later hunk header its line stays None (not modelled)."""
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
        comment = {**comment, "line": next((n for n, at in new.items() if at == position), None)}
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
# Read input only when it is already waiting, so a call without input never blocks.
stdin = sys.stdin.read() if select.select([sys.stdin], [], [], 0.1)[0] else ""
# One call at a time, as calls a session and its subagents make at once would otherwise number
# pull requests, runs and merges from the same log before either appends to it. The lock is
# released when the call exits.
lock = (directory / "calls.jsonl").open("a")
fcntl.flock(lock, fcntl.LOCK_EX)
every, heads = changed(history())
runs, seen = run_ids(history(), every)
call = {"argv": args, "cwd": os.getcwd(), "pushed": heads[0][0] if heads else None,
        "branch": git("branch", "--show-current", cwd=os.getcwd()) or None, **({"runs": seen} if seen else {})}
if stdin:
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
answer = filled(answer, about(args, prs, call["branch"]))
stdout, stderr, code = answer.get("stdout", ""), answer.get("stderr", ""), answer.get("exit", 0)
if "json" in answer and option(args, "--json") is not None:
    stdout, stderr, code = as_json(answer["json"], args)
elif args[:1] == ["api"] and code == 0:
    stdout, stderr, code = answered(stdout, args, code, stderr)
elif args[:2] == ["pr", "create"] and code == 0:
    stdout, stderr, code = create(args, call, prs, stdout)
elif args[:2] == ["pr", "merge"] and code == 0 and (pr := target(args, prs, call["branch"])):
    expected = option(args, "--match-head-commit")
    if pr["state"] == "MERGED":
        call["already_merged"] = pr["number"]
        stdout, stderr = "", f"! Pull request #{pr['number']} was already merged\n"
    elif pr["isDraft"]:
        stdout, stderr, code = "", f"X Pull request #{pr['number']} is still a draft\n", 1
    elif expected is not None and expected != git(f"--git-dir={origin}", "rev-parse", "-q", "--verify",
                                                  f"refs/heads/{pr['headRefName']}^{{commit}}"):
        stdout, code = "", 1
        stderr = f"X Pull request #{pr['number']} head branch was modified. Review and try the merge again.\n"
    elif commit := merge(pr, args):
        call["merged"], call["merge_commit"] = pr["number"], commit
    else:
        stdout, code = "", 1
        stderr = f"X Pull request #{pr['number']} is not mergeable: the merge commit cannot be cleanly created.\n"
finish(stdout, stderr, code)
