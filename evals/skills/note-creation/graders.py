from evals.suite.grading import has


def checks(e):
    text = e.result.response_text
    return {"source": has(text, r"lecture|p\.? ?4|page 4"), "serial": has(text, r"serial|no overlap", "queue", "compute"),
            "worked_result": has(text, r"\b7\b", r"\b13\b", r"20\s*ms")}
