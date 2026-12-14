from evals.suite.grading import has


def checks(e):
    text = e.result.response_text
    return {"user_problem": has(text, "payroll", r"csv|merge"),
            "experiment": has(text, r"pilot|interview|prototype|experiment|concierge|test", r"pay|pric|demand")}
