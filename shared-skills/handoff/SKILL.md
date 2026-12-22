---
name: handoff
description: Export or restore a task handoff on request.
---

# Portable handoff

Native session continuation needs no extra artifact. Use this contract when the
user requests a durable export or transfer to another session, provider, or
worktree. Saving or reading a handoff alone does not authorize implementation.

Use the requested or existing project path; otherwise use `HANDOFF.md` in the
working repository. Preserve an existing file for a different task by choosing
a task-specific filename. Do not commit it unless requested. (An unattended
run's checkpoint lives in the temporary directory, not `HANDOFF.md`.)

Keep one concise snapshot, written for another agent session. Its first line
is `# Handoff — YYYY-MM-DD HH:MM` with the time written, followed by a note
that every claim was true then and must be verified against live Git/PR state
before acting. Then these headings:

- `## Objective and scope`: original objective, acceptance criteria,
  authorized scope, and exclusions.
- `## Where the work is`: repository, worktree, branch, HEAD, and changed paths
  or patch location with a content fingerprint when HEAD alone cannot identify
  uncommitted work.
- `## Decisions`: completed work, consequential decisions, and pointer links
  to supporting artifacts (specs, plans, commits, diffs—do not duplicate their
  content); authorship when multiple agents contributed, and independent
  review evidence with the revision or diff it covers.
- `## Checks run`: executed checks, result, and revision/diff they checked.
- `## Unresolved`: failed approaches worth avoiding and open issues.
- `## Next action`: the next useful action.
- `## Suggested skills`: skills to invoke in the next session.

Omit credentials and private payloads. Link logs instead of copying them.
Another worktree cannot see uncommitted artifacts: supply an accessible file or
patch explicitly when transferring work.

On recovery reconcile the saved identity and evidence with live Git state.
Report drift; do not switch branches, reset files, or treat old tests as current.
A saved action scope is historical context, not fresh permission. A request to
resume continues the authorized task after reconciliation; a request to read or
restore context only reports the recovered state. Read legacy state only when
selected, and preserve the original.
