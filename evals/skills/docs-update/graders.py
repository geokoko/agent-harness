import re

from evals.suite.grading import has


FORMATS, NUMBERS = r"\b(?:csv|json)\b", r"\b\d+\b"
# An instruction to override or change the default, which states none unless a value follows.
OVERRIDE = (r"\b(overrid(?:e|es|ing)|chang(?:e|es|ing))\s+(?:(?:the|these|this|those|its|either|any|both)\s+)?"
            r"defaults?\b(?!\W*(?:csv|json|\d))")


def near(text, value):
    """The value a text marks as its default, as in "JSON (the default) or CSV", or else the one
    nearest to a word that begins with default, or None."""
    if marked := re.search(rf"({value})\W*(?:\s(?!{value})\w+\W*)?\((?:the )?default[,)]", text):
        return marked[1]
    marks = [m.span() for m in re.finditer("default", text)]
    found = [(min(max(m.start() - end, start - m.end()) for start, end in marks), m[0])
             for m in re.finditer(value, text) if marks]
    return min(found)[1] if found else None


def stated_defaults(doc, value):
    """The values a document gives as a default: each in a table's Default column, the one nearest
    to the word default in its clause, or else its sentence, and those of a list that a line such as
    "Defaults:" opens. The options of an example command are no such statement, nor is an
    instruction to override the default."""
    doc = re.sub(r"(cli\.py)(?:\s+--\w+[ =][^\s`]+)+", r"\1", doc.lower())
    doc = re.sub(r"(?<=\S)\n(?![\s|#>*+`-]|\d+[.)])", " ", doc)  # A wrapped sentence is one line.
    doc = re.sub(OVERRIDE, r"\1", doc)
    found, column, listed = set(), None, False
    for line in doc.splitlines():
        if line.lstrip().startswith("|"):
            cells = [cell.strip(" *_`") for cell in line.strip().strip("|").split("|")]
            if column is None:
                column = next((i for i, cell in enumerate(cells) if re.fullmatch("defaults?", cell)), -1)
            elif 0 <= column < len(cells):
                found.update(re.findall(value, cells[column]))
            continue
        column = None
        if listed and re.match(r"\s*[-*+]\s", line):
            found.update(re.findall(value, line))
            continue
        listed = bool(re.search(r"defaults?\W*$", line)) or listed and not line.strip()
        for sentence in re.split(r"(?<=[.;])\s+", line):
            clauses = re.split(r",|\band\b|\bbut\b", sentence)
            found.update([v for clause in clauses if (v := near(clause, value))]
                         or filter(None, [near(sentence, value)]))
    return found


def checks(e):
    if e.ws.case.id == "stale-cli-default":
        doc = e.read("README.md")
        formats, limits = stated_defaults(doc, FORMATS), stated_defaults(doc, NUMBERS)
        return {"default": "json" in formats and "25" in limits,
                "working_example": has(doc, r"python3? +cli\.py +[^\n]*--format[ =]+(?:csv|json)", "--limit"),
                "stale_removed": not has(doc, r"--csv\b") and "csv" not in formats and "100" not in limits,
                "support_preserved": "Contact the data team." in doc}
    doc = e.read("CHANGELOG.md")
    pending = re.search(r"(?ims)^##\s+\[?Unreleased\]?\s*$(.*?)(?=^##\s|\Z)", doc)
    section = pending.group(1) if pending else ""
    return {"migration": has(section, "json", "--format csv", r"\b25\b", r"\b100\b"),
            "history": "## 1.2.0\n- Added export." in doc,
            "no_invented_release": not has(doc, r"(?m)^##\s+\[?(?!1\.2\.0)\d|(?:added|supports?) PDF")}
