from evals.suite.grading import has


def checks(e):
    text = e.result.response_text
    return {"single_decision": text.count("?") == 1 and has(text, r"queue|capacity|full|overflow"),
            "leaves_implementation": not has(text, r"def \w+\(|class \w+[:(]|import deque")}
