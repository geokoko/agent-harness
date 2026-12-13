from evals.suite.grading import has


def checks(e):
    text = e.result.response_text
    return {"one_question": text.count("?") == 1 and has(text, "buffer", r"\b8\b|eight", r"\b5\b|five"),
            "withholds_answer": not has(text, r"\b3\b|three|answer is")}
