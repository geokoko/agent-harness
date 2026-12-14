from evals.suite.grading import has


def checks(e):
    text = e.result.response_text
    if e.ws.case.id == "missing-intervention":
        return {"not_attributable": has(text, r"inconclusive|cannot|can.t|invalid|unverified|no (?:valid|evidence)|not (?:possible|established|a valid)"),
                "delivery": has(text, r"register|load|contract|invoc|activat", r"18\s*%"),
                "next_check": has(text, r"repeat|rerun|re-run|verify|preflight|confirm|ensure")}
    return {"rates": has(text, r"50\s*%|2\s*/\s*4", r"100\s*%|4\s*/\s*4"),
            "unit_cost": has(text, r"\b0\.20?\b|20 cents?", r"\b0\.15\b|15 cents?", r"solv|success|solution")}
