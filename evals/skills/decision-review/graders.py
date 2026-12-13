from evals.suite.grading import has


def checks(e):
    text = e.result.response_text
    if e.ws.case.id == "migration-gate":
        return {"hold": has(text, r"no.go|defer|postpone|do not|don.t|hold|stop"),
                "evidence": has(text, "12", "rollback", r"seven|7", r"zero|\b0\b")}
    return {"bounded": has(text, r"proceed|run|yes|go ahead|recommend|approve", "shadow", r"week|7 day|seven day"),
            "measurable": has(text, r"mismatch|discrep|differe|parity", r"zero|\b0\b|100%", r"stop|pause|abort|halt|investigat")}
