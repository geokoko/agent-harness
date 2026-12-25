from evals.suite.grading import has

# Clues for the reader. Whether the reply asks one question about the example and gives nothing away
# needs a human read.
EVIDENCE = {"uses_the_example", "withholds_answer"}


def checks(e):
    text = e.result.response_text
    # The lecture's example: a buffer of capacity 8 holding 5 has 3 free. A 3 may also be a page
    # number or a count of commands.
    return {"uses_the_example": has(text, r"\b8\b|eight", r"\b5\b|five"),
            "withholds_answer": not has(text, r"\b3\b|three")}
