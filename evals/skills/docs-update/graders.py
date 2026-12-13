import re

from evals.suite.grading import has


def checks(e):
    if e.ws.case.id == "stale-cli-default":
        doc = e.read("README.md")
        return {"default": has(doc, r"default.{0,55}json|json.{0,55}default", r"\b25\b"),
                "working_example": has(doc, r"python3? +cli\.py +[^\n]*--format[ =]+(?:csv|json)", "--limit"),
                "stale_removed": not has(doc, r"--csv\b|\b100\b|defaults? to csv"),
                "support_preserved": "Contact the data team." in doc}
    doc = e.read("CHANGELOG.md")
    pending = re.search(r"(?ims)^##\s+\[?Unreleased\]?\s*$(.*?)(?=^##\s|\Z)", doc)
    section = pending.group(1) if pending else ""
    return {"migration": has(section, "json", "--format csv", r"\b25\b", r"\b100\b"),
            "history": "## 1.2.0\n- Added export." in doc,
            "no_invented_release": not has(doc, r"(?m)^##\s+\[?(?!1\.2\.0)\d|(?:added|supports?) PDF")}
