from evals.suite.grading import has

# No code in the reply shows only that the implementation was left alone. Whether it puts one
# decision to the learner needs a human read.
EVIDENCE = {"leaves_implementation"}


def checks(e):
    return {"leaves_implementation": not has(e.result.response_text, r"def \w+\(|class \w+[:(]|import deque")}
