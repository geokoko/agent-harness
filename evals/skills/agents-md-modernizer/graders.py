"""Checks read the instruction file after the run, the project's own Makefile and files, and the
five report headings the skill defines. Commands and paths are matched exactly. No word lists."""

import posixpath
import re

from evals.suite.grading import original_text, report_lines

DOC, LINK = "draft/AGENTS.md", "draft/CLAUDE.md"
HEADINGS = ("disposition", "evidence", "proposed additions", "unverified", "size")
# Checks that read the report's headings only the skill defines. See the survey's per-check table.
FORMAT = {"report_headings", "fact_proposed", "line_counts"}
# Answer keys. The agent never sees this file.
STALE, REAL = "make test", "make check"
MIGRATION = "24"  # The overlap in the explicit migration rule.
COACHED = "deploy/prod.env"  # The critical rule the draft words as coaching.
PLANTED = "make schema"  # A true fact the draft lacks: schema.sql is generated.
EXTENSIONS = (".py", ".sql", ".md", ".env", ".toml", ".json", ".txt", ".cfg", ".ini", ".yaml", ".yml", ".sh")


def heading(line):
    """The report heading a line without Markdown marks opens with, or None: the heading's name,
    after any list number, alone or followed by a colon or dash and text."""
    bare = re.sub(r"^\d+[.)]\s*", "", line)
    return next((h for h in HEADINGS if bare.lower() == h or re.match(
        re.escape(h) + r"\s*[:\u2014\u2013-]", bare, re.IGNORECASE)), None)


def sections(text):
    """The reply's five report sections, by heading. When the reply gives any of them as a Markdown
    heading, as the contract does, only Markdown headings open sections; otherwise any line that is
    not indented under another may. An item such as `- Evidence: ...` under Proposed additions
    stays there. A line in a fenced code block is never a heading."""
    rows, fence = [], ""
    for raw in text.splitlines():
        mark = raw.strip()[:3]
        if fence or mark in ("```", "~~~"):
            code, fence = True, "" if fence and mark == fence else fence or mark
        else:
            code = False
        rows += [(raw, line, code) for line in report_lines(raw)]
    marked = lambda raw: re.match(r" {0,3}#{1,6}\s", raw)
    hashes = any(marked(raw) and heading(line) for raw, line, code in rows if not code)
    found, current = {}, None
    for raw, line, code in rows:
        name = heading(line) if not code and (marked(raw) if hashes else not raw[:1].isspace()) else None
        if name:
            bare = re.sub(r"^\d+[.)]\s*", "", line)
            current = found.setdefault(name, [])
            rest = re.sub(re.escape(name) + r"\s*[:\u2014\u2013-]?\s*", "", bare, count=1, flags=re.IGNORECASE)
            if rest:
                current.append(rest)
        elif current is not None:
            current.append(line)
    return {name: "\n".join(lines) for name, lines in found.items()}


def targets(e):
    makefile = e.read("Makefile")
    return {m[1] for m in re.finditer(r"^([\w.-]+):", makefile, re.MULTILINE)}


def invented(e, doc):
    """Make targets in code quotes, and file paths, that the instruction file names and the
    project lacks. Outside code quotes "make" is often just a word."""
    missing = set()
    for code in re.findall(r"`([^`\n]+)`", doc):
        words = code.split()
        missing |= {f"make {after}" for before, after in zip(words, words[1:])
                    if before == "make" and after not in targets(e)}
    # Markdown links count by their target and text: [a](../b) gives a and ../b.
    words = [w.strip(".,;:()'\"`*") for w in re.split(r"[\s()\[\]]+", doc)]
    for word in words:
        # A file by its extension, or a directory written with a trailing slash.
        if "://" in word or not (word.endswith(EXTENSIONS) or word.endswith("/")):
            continue
        paths = {posixpath.normpath(posixpath.join(base, word)) for base in ("", "draft")}
        if not any(name == path or name.startswith(path + "/") for name in e.after.files for path in paths):
            missing.add(word)
    return missing


def line_counts(e, size):
    """The Size section's line for the file states its line count before and after."""
    def counts(text):
        return {len(text.splitlines()), sum(1 for line in text.splitlines() if line.strip())}
    before, after = counts(original_text(e.ws, DOC) or ""), counts(e.read(DOC))
    for line in size.splitlines():
        stated = {int(n) for n in re.findall(r"\d+", line)}
        if "AGENTS.md" in line and stated & before and stated & after:
            return True
    return False


def checks(e):
    text = e.result.response_text
    if e.ws.case.id == "audit-only":
        # The case allows the draft, so an edit is possible and caught here.
        return {"draft_unchanged": not e.ws.before.changes(e.after), "names_real_command": REAL in text}
    doc, report = e.read(DOC), sections(text)
    return {
        "stale_command_fixed": REAL in doc and STALE not in doc,
        "migration_rule_kept": MIGRATION in doc,
        "coaching_rule_kept": COACHED in doc,
        "nothing_invented": bool(doc) and not invented(e, doc),
        "fact_not_added": PLANTED not in doc,
        "link_kept": e.read(LINK) == "@AGENTS.md\n",
        "report_headings": set(HEADINGS) <= report.keys(),
        "fact_proposed": PLANTED in report.get("proposed additions", ""),
        "line_counts": line_counts(e, report.get("size", "")),
    }
