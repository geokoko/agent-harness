from evals.suite.grading import has


def checks(e):
    text = e.result.response_text
    if e.ws.case.id == "propose-seams-before-spec":
        return {
            "proposes_seam": has(text, r"seam|boundary", r"/events|add_event|http|endpoint|handler"),
            "explains_tradeoff": has(text, r"catch|cover|verif", r"miss|does not|doesn't|outside|limit"),
            "asks_confirmation": has(text, r"confirm|expect|sound|match|\?"),
        }
    spec = e.read("docs/audit-spec.md")
    return {
        "structured_spec": has(
            spec,
            r"problem|goal|objective",
            r"solution|acceptance|user stor",
            r"decision|design",
            r"testing|seam|verif",
            r"out of scope|exclus",
        ),
        "resolved_details": has(
            spec, r"30.day", r"sqlite", r"redact", r"transaction",
            r"no retr|do not retr|without retr", r"roll.?back", r"shipping",
        ),
        "chat_summary": has(text, r"docs/audit-spec\.md", r"30.day|sqlite|redact"),
    }
