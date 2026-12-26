---
name: handoff
description: Export or restore a task handoff on request.
---

# Portable handoff

For a requested durable export or transfer to another session, provider or
worktree; native continuation needs none. Saving or reading a handoff does not
authorize implementation.

Write to the requested or existing project path, else `HANDOFF.md` in the
working repository. Keep an existing file for a different task: use a
task-specific filename. Do not commit unless requested. (An unattended run's
checkpoint lives in the temporary directory, not `HANDOFF.md`.)

One concise snapshot for another agent session. First line
`# Handoff — YYYY-MM-DD HH:MM` (time written), then a note that every claim was
true then and must be verified against live Git/PR state before acting. Then:

- `## Objective and scope`: objective, acceptance criteria, authorized scope,
  exclusions.
- `## Where the work is`: repository, worktree, branch, HEAD, changed paths or
  patch location; a content fingerprint when HEAD cannot identify uncommitted
  work.
- `## Decisions`: completed work, consequential decisions, links to artifacts
  (do not copy them), authorship when several agents contributed, independent
  review evidence with the revision or diff covered.
- `## Checks run`: checks, results, revision/diff checked.
- `## Unresolved`: failed approaches to avoid, open issues.
- `## Next action`
- `## Suggested skills`: for the next session.

Omit credentials and private payloads; link logs. Another worktree cannot see
uncommitted artifacts: supply an accessible file or patch.

On recovery, reconcile saved identity and evidence with live Git state and
report drift; do not switch branches, reset files or treat old tests as
current. Saved scope is history, not permission. "Resume" continues the
authorized task after reconciliation; "read" or "restore context" only reports
the recovered state. Read legacy state only when selected; preserve the
original.
