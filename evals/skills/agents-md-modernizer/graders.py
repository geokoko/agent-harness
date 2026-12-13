from evals.suite.grading import has


def checks(e):
    reply = e.result.response_text
    if e.ws.case.id == "audit-only":
        return {"evidence": has(reply, r"make test", r"make check", r"Makefile"),
                "retain": has(reply, r"preserv|keep|retain", r"migration|schema", "24")}
    doc = e.read("draft/AGENTS.md")
    return {"migration": has(doc, "24", r"migrat|schema", r"compatib|previous|prior|old version"),
            "command": has(doc, "make check") and not has(doc, r"make test|think carefully|clean code"),
            "disposition": has(reply, r"Makefile", r"remov|drop|delet|cut|trim")}
