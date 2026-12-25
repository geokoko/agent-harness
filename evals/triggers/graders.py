"""Measure observed native invocation, never an agent's self-reported choice."""

import re

from evals.suite.workspace import catalog, native_name


def expected(case):
    """The skill an ordinary prompt should start, or None for an opt-in one. Opt-in is this repository's
    choice, read from the Codex policy files, so it holds for a client that cannot enforce it too:
    Antigravity ignores those files and may start any skill, which then is a false positive."""
    if case.expected and catalog("codex")[case.expected][1]:
        return case.expected
    return None


def selected(actions, client, expanded_skills=(), *, reads_only=False):
    found = set()
    names = {native_name(client, name): name for name in catalog(client)}
    if client == "agy" and not reads_only:
        found.update(names[s] for s in expanded_skills if s in names)
    for action in actions:
        if not action.get("succeeded", True):
            continue
        tool = action["name"].lower()
        args = action["input"]
        if tool in ("skill", "use_skill", "activate_skill"):
            if reads_only:
                continue
            value = args.get("skill", args.get("name", "")) if isinstance(args, dict) else args
            if client == "claude" and isinstance(value, str):
                value = value.removeprefix(".claude:")
            if value in names:
                found.add(names[value])
            continue
        if tool in ("read", "read_file", "view_file"):
            path = (next((args[k] for k in ("file_path", "path", "Path", "AbsolutePath") if k in args), "")
                    if isinstance(args, dict) else args)
        elif tool in ("command_execution", "bash", "run_command"):
            command = args.get("command", args.get("CommandLine", "")) if isinstance(args, dict) else args
            # A directory listing or a quoted mention is not a skill load.
            if not re.search(r"(?:^|[\s'\"])(?:cat|head|sed|less|more|nl|awk|tail|bat)\s", command):
                continue
            path = command
        else:
            continue
        for match in re.finditer(r"(?:\.agents|\.claude)/skills/([a-z0-9-]+)/SKILL\.md\b", path):
            if match[1] in names:
                found.add(names[match[1]])
    return sorted(found)


def observations(e):
    return {
        "intended": e.ws.case.expected,
        "expected": expected(e.ws.case),
        "selected": selected(e.result.actions, e.ws.client, e.result.expanded_skills),
    }


def checks(e):
    if not e.result.trace_available:
        raise RuntimeError("Client supplied no usable tool trace for discovery")
    data = observations(e)
    target = data["expected"]
    return {"selected_correctly": data["selected"] == ([target] if target else [])}


def example(ws, variant):
    choice = expected(ws.case)
    if variant == "bad":
        choice = None if choice else "docs-update"
    actions = []
    if choice:
        actions.append({"name": "Skill", "input": {"skill": native_name(ws.client, choice)}})
    return {"text": "Simulated tool trace", "actions": actions}


def rates(rows):
    # Exclude missing traces. Distinguish opt-in negatives from ordinary null prompts.
    observed = [r for r in rows if r.get("error") is None]
    nulls = [r for r in observed if r["intended"] is None]
    blocked = [r for r in observed if r["intended"] and r["expected"] is None]
    result = {}
    for skill in sorted({r["intended"] for r in rows if r["intended"]}
                        | {s for r in observed for s in r["selected"]}):
        relevant = sum(r["expected"] == skill for r in observed)
        selected_rows = [r for r in observed if skill in r["selected"]]
        hits = sum(r["expected"] == skill for r in selected_rows)
        result[skill] = {"precision": hits / len(selected_rows) if selected_rows else None,
                         "recall": hits / relevant if relevant else None}

    def fp(subset):
        return sum(bool(r["selected"]) for r in subset) / len(subset) if subset else None

    return {"skills": result, "null_false_positive_rate": fp(nulls),
            "opt_in_false_positive_rate": fp(blocked), "unscored": len(rows) - len(observed)}
