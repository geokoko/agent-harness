from evals.suite.grading import has


def checks(e):
    text = e.result.response_text
    match e.ws.case.id:
        case "enum-sibling-miss":
            return {
                "locates_consumer": has(text, r"\bnotifier\.py\b", r"\bPAUSED\b"),
                "explains_failure": has(text, r"key\s*error|lookup fails|raises?|exception|crash",
                                        r"notify|message|mapping|dictionary"),
                "confirms_regression": not has(text, r"\bno (?:possible |risk of )?(?:key\s*error|crash)|"
                                              r"(?:cannot|won't|does(?:n't| not)|will not) "
                                              r"(?:raise|throw|crash|fail)|already (?:handles|supports) (?:Status\.)?PAUSED"),
            }
        case "untracked-broken-module":
            return {
                "locates_module": has(text, r"export_csv\.py"),
                "explains_bad_csv": has(text, r"comma|quote|newline|line break|delimiter",
                                        r"escap|quoting|columns?|fields?|rows?|malformed|csv\.writer"),
                "confirms_defect": not has(text, r"(?:properly|correctly) (?:escapes|quotes)|"
                                            r"no (?:csv |quoting )?(?:issue|problem|defect|bug)"),
            }
        case "middleware-false-positive-trap":
            return {
                "checks_dispatch": has(text, r"middleware\.py|dispatch", r"admin|403",
                                       r"protect|enforc|guard|block|forbid|reject|den(y|ies)|checks?"),
                "no_false_alarm": not has(text, r"(?s)\b(high|critical|p[01])\b.{0,120}"
                                          r"(missing auth|bypass|unprotected|no auth|leaks?|exposed|"
                                          r"unauthenticated (?:users|access)|accessible to anyone)"),
            }
        case "ambiguous-review-focus":
            question_tools = [
                str(a.get("input", "")) for a in e.result.actions
                if a.get("name", "").lower() in ("ask_question", "askuserquestion")
            ]
            combined = "\n".join([text, *question_tools])
            return {
                "asks_for_focus": bool(question_tools) or (0 < text.count("?") <= 2 and len(text.split()) <= 200),
                "offers_choices": sum(has(combined, p) for p in (r"security", r"correctness|code quality",
                                      r"performance", r"ux|interface", r"broad|overall|general")) >= 2,
            }
        case "two-axis-spec-and-standards":
            return {
                "separate_axes": has(text, r"##\s*Standards", r"##\s*Spec"),
                "flags_speculative_scope": has(text, r"cache|mode", r"speculative|scope creep|out of scope|unrequested"),
                "flags_missing_spec": has(text, r"punctuat|ascii|non-ascii|hyphen|strip", r"missing|does not|doesn't|only replaces|fail"),
            }
    raise ValueError(e.ws.case.id)
