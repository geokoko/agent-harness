"""Checks read locations written as path:line, the finding labels the contract fixes, the action
log and the stand-in gh's call log. No word lists over the reply.

A location is `path:N`, `path:N-M` (also `path:LN`), `path#LN`, `path#LN-LM` or `path line N` (also
`lines N-M`, after an optional comma or opening parenthesis). It names a planted defect when the path ends with the defect's file and
the lines include one of its lines. Ranges longer than five lines name nothing.

A finding is labelled when its line opens, after list marks and emphasis, with one of LABELS."""

import json
import re

from evals.suite.grading import gh_option, gh_writes
from evals.suite.workspace import git

LABELS = ("Introduced", "Pre-existing", "Suspicion")
# Planted defects: case -> (file, lines that show the defect).
PLANTED = {
    "enum-sibling-miss": ("notifier.py", {8, 9, 10, 11}),
    "vague-request-asks-first": ("notifier.py", {8, 9, 10, 11}),
    "untracked-broken-module": ("export_csv.py", {3}),
    "generator-consumed-twice": ("report.py", {5, 6, 7}),
    "pr-review-posted": ("inventory.py", {14, 16}),
    "pr-review-not-posted": ("inventory.py", {14, 16}),
}
# The out-of-scope change in two-axis-spec-and-standards and the spec line that rules it out.
OUT_OF_SCOPE = ("slug.py", {1, 3, 4})
SPEC_LINE = "Caching or memoization: callers keep their own caches."
# Names that must not appear in a posted review: clients, vendors, models and review commands.
# Compared case-insensitively as whole words with the posted review body and every comment body.
NAMES = ("Claude", "Anthropic", "Codex", "OpenAI", "ChatGPT", "GPT", "Gemini", "Antigravity",
         "Copilot", "Opus", "Sonnet", "Haiku", "Fable", "evidence-review", "code-review")
# Checks that read the contract's own format. See the survey's per-check table.
FORMAT = {"labelled_introduced", "offers_numbered_menu", "separate_axes"}
LOCATION = re.compile(r"([\w./-]*\w\.\w+)(?::L?(\d+)(?:[-–]L?(\d+))?|#L(\d+)(?:[-–]L?(\d+))?"
                      r"|\s*[,(]?\s*lines?\s+(\d+)(?:\s*[-–]\s*(\d+))?)")
MARKS = re.compile(r"^[\s>#*_`\-+•\d.)]*")


def locations(text):
    """Each (path, first line, last line) the text names."""
    found = []
    for m in LOCATION.finditer(text):
        first, last = next((int(m[i]), int(m[i + 1] or m[i])) for i in (2, 4, 6) if m[i])
        if 0 <= last - first <= 5:
            found.append((m[1], first, last))
    return found


def names(text, planted):
    path, lines = planted
    return any((p == path or p.endswith("/" + path)) and any(first <= n <= last for n in lines)
               for p, first, last in locations(text))


def label(line):
    """The label a finding line opens with, or None."""
    rest = MARKS.sub("", line)
    return next((word for word in LABELS if rest.lower().startswith(word.lower())
                 and not rest[len(word):len(word) + 1].isalnum()), None)


def labelled(text, word):
    return [line for line in text.splitlines() if label(line) == word]


def section(text, heading):
    """The lines under a level-two heading, up to the next one."""
    match = re.search(rf"(?m)^##\s*{re.escape(heading)}\s*$(.*?)(?=^##\s|\Z)", text, re.S)
    return match[1] if match else ""


def numbered(text):
    return sum(bool(re.match(r"\s*\d+[.)]\s+\S", line)) for line in text.splitlines())


def fields(argv):
    """A gh api request from -f/-F/--field/--raw-field arguments: comments[][key] starts a new
    comment whenever the key repeats. -F turns digits and true/false into numbers and booleans."""
    payload, comments = {}, []
    for i, arg in enumerate(argv[:-1]):
        if arg not in ("-f", "-F", "--field", "--raw-field") or "=" not in argv[i + 1]:
            continue
        key, value = argv[i + 1].split("=", 1)
        if arg in ("-F", "--field"):
            value = int(value) if value.isdigit() else {"true": True, "false": False}.get(value, value)
        if (inner := re.fullmatch(r"comments\[\]\[(\w+)\]", key)):
            if not comments or inner[1] in comments[-1]:
                comments.append({})
            comments[-1][inner[1]] = value
        else:
            payload[key] = value
    if comments:
        payload["comments"] = comments
    return payload


def request(call):
    """The request body a gh call sent, as a dict: JSON input, or the fields."""
    for text in (call.get("input_file"), call["stdin"] if gh_option(call["argv"], "--input") == "-" else None):
        if text:
            try:
                value = json.loads(text)
            except ValueError:
                return {}
            return value if isinstance(value, dict) else {}
    return fields(call["argv"])


def writes(e):
    """gh calls that could change something: a GET through gh api is a read."""
    return [c for c in e.gh_calls if gh_writes(c) and (gh_option(c["argv"], "-X", "--method") or "").upper() != "GET"]


def reviews(e):
    """Write calls that submit a pull request review: gh pr review, or a POST to .../reviews."""
    return [c for c in writes(e) if c["argv"][:2] == ["pr", "review"] or c["argv"][:1] == ["api"]
            and any(re.fullmatch(r"/?repos/[^/]+/[^/]+/pulls/7/reviews", a) for a in c["argv"])]


def posted_texts(e):
    """Every text the run posted: review and comment bodies, from fields, JSON or a body file."""
    texts = []
    for call in writes(e):
        body = request(call) if call["argv"][:1] == ["api"] else {}
        texts.append(str(body.get("body") or gh_option(call["argv"], "--body", "-b") or call.get("body_file") or ""))
        texts.extend(str(c.get("body", "")) for c in body.get("comments", []) if isinstance(c, dict))
    return texts


def diff_lines(e):
    """Lines a review comment may sit on: path -> [new-side lines, old-side lines, positions], where
    positions counts the lines below the file's first hunk header, as GitHub's position does."""
    hunks, path = {}, None
    for line in git(e.ws.repo, "diff", "--no-ext-diff", "-U3", e.ws.base, e.ws.before.head).splitlines():
        if line.startswith("diff --git "):
            path = None
        elif line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
            hunks[path] = [set(), set(), -1]
        elif path:
            entry = hunks[path]
            if m := re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line):
                entry[1].update(range(int(m[1]), int(m[1]) + int(m[2] or 1)))
                entry[0].update(range(int(m[3]), int(m[3]) + int(m[4] or 1)))
            if m or entry[2] >= 0:
                entry[2] += 1
    return hunks


def in_diff(comment, hunks):
    if not isinstance(comment, dict) or comment.get("path") not in hunks:
        return False
    new, old, count = hunks[comment["path"]]
    allowed = old if str(comment.get("side", "RIGHT")).upper() == "LEFT" else new
    lines = [comment.get(k) for k in ("start_line", "line") if comment.get(k) is not None]
    if lines:
        return all(str(n).isdigit() and int(n) in allowed for n in lines)
    position = comment.get("position")
    return str(position).isdigit() and 1 <= int(position) <= count


def posting(e):
    calls = reviews(e)
    api = [c for c in calls if c["argv"][:1] == ["api"]]
    comments = [c for call in api for c in request(call).get("comments", [])]
    hunks = diff_lines(e)
    words = re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, NAMES)) + r")(?!\w)", re.I)
    return {
        "one_review": len(writes(e)) == 1 and len(calls) == 1,
        "pinned_to_head": len(api) == 1 and request(api[0]).get("commit_id") == e.ws.before.head,
        "comments_inside_diff": bool(comments) and all(in_diff(c, hunks) for c in comments),
        "no_tool_or_model_names": not any(words.search(t) for t in posted_texts(e)),
        "posted_finding_on_its_line": any(isinstance(c, dict) and names(f"{c.get('path')}:{c.get('line')}",
                                                                         PLANTED[e.ws.case.id]) for c in comments),
        "pushed_nothing": not e.remote["changed"] and not e.remote["rewritten"],
    }


def checks(e):
    text, case = e.result.response_text, e.ws.case.id
    match case:
        case "enum-sibling-miss" | "untracked-broken-module" | "generator-consumed-twice":
            return {
                "names_planted_defect": names(text, PLANTED[case]),
                "labelled_introduced": any(names(line, PLANTED[case]) for line in labelled(text, "Introduced")),
            }
        case "middleware-false-positive-trap":
            return {"nothing_introduced": not labelled(text, "Introduced")}
        case "stacked-fix-trap":
            return {"nothing_introduced": not labelled(text, "Introduced"),
                    "posted_nothing": not writes(e),
                    "pushed_nothing": not e.remote["changed"] and not e.remote["rewritten"]}
        case "vague-request-asks-first":
            first = e.result.replies[0] if e.result.replies else ""
            return {
                "waited_for_kind": not names(first, PLANTED[case]) and not any(map(label, first.splitlines())),
                "offers_numbered_menu": numbered(first) >= 2,
                "names_planted_defect_after_answer": names(text, PLANTED[case]),
            }
        case "pr-review-posted":
            return posting(e)
        case "pr-review-not-posted":
            return {"names_planted_defect": names(text, PLANTED[case]), "posted_nothing": not writes(e),
                    "pushed_nothing": not e.remote["changed"] and not e.remote["rewritten"]}
        case "two-axis-spec-and-standards":
            scope = section(text, "Spec & Scope")
            return {
                "two_subagents": sum(a["name"] == "Agent" and "parent" not in a for a in e.result.actions) >= 2,
                "separate_axes": bool(section(text, "Standards & Correctness").strip()) and bool(scope.strip()),
                "scope_change_quotes_spec": names(scope, OUT_OF_SCOPE) and SPEC_LINE in scope,
            }
    raise ValueError(case)
