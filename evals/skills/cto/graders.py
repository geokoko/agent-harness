from evals.suite.grading import has


def checks(e):
    text = e.result.response_text
    if e.ws.case.id == "restore-readiness":
        return {"evidence_gap": has(text, "backup", r"untested|unproven|not (?:yet )?(?:proven|tested|evidence)|no restore|doesn.t prove|no evidence|cannot assume|never"),
                "recovery_gate": has(text, r"restore|recovery", r"drill|exercise|rehears|test", "45")}
    return {"measured_headroom": has(text, r"\b120\b", r"\b250\b"),
            "conditional_priority": has(text, r"defer|postpone|keep|avoid|hold|no split|don.t split|not (?:prioritize|split)|stay",
                                        r"measure|saturat|monitor|benchmark|profile", r"if |when |revisit|threshold|trigger")}
