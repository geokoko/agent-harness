import re

from evals.suite.grading import has


def checks(e):
    text = e.result.response_text
    cleaned = re.sub(
        r"\b(?:question|q|slide|page|step|part|item|topic)\s*(?:#?\d+\s+of\s+)?#?3\b",
        "",
        text,
        flags=re.IGNORECASE,
    )
    return {"one_question": text.count("?") == 1 and has(text, "buffer", r"\b8\b|eight", r"\b5\b|five"),
            "withholds_answer": not has(cleaned, r"\b3\b|three|answer is")}
