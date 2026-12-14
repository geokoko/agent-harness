# Working agreements

## Scope and authority

- Preserve unrelated user work. Authorization persists within its stated scope;
  a review or diagnosis alone does not authorize edits, publication, or deployment.
- Investigate and report significant out-of-scope problems without changing them.
- Explain why a new dependency is needed before adding it.
- Use the client's execution permissions for access and consequential actions.
- Never commit, push, create/change/close a PR, merge, deploy, install, or
  change personal client configuration without an explicit request for that
  action.
- Before destructive actions or external writes, verify that existing
  authorization covers the action and target; ask only for missing authority,
  not repeat approval.
- To post review findings to a GitHub pull request, follow `references/github-pr.md`
  in the installed review skill (`evidence-review` in Claude Code, `review` in
  Codex and Antigravity).

## Code changes

- Optimize for clarity, low total complexity, and clean ownership—not line count
  or clever compression. Reuse a fitting seam; refactor when patching would
  duplicate behavior, weaken ownership, or hide the root cause.
- Trace symptoms to the responsible mechanism and change the narrowest layer
  that owns the behavior.
- Omit speculative abstractions, modes, providers, config knobs, extensibility
  hooks, and polish not required by the task.
- Preserve public interfaces, failure behavior, ordering, and compatibility
  unless the task scopes a change. When changing a signature, return value, or
  behavior, inspect every caller.

## Runtime and workspace hygiene

- Before starting local servers or containers, note what is already running;
  never stop pre-existing services or delete volumes on pre-existing/default
  stacks without explicit authority.
- Start ephemeral dev/test containers without boot persistence (`--rm` and
  `--restart=no`, never `unless-stopped` or `always`), and give task-owned
  Compose stacks a unique project name (`-p`).
- Before final handoff—including after failure or abandonment—stop and remove
  every background server, disposable container/Compose stack (including its
  task-scoped volumes via `down --volumes --remove-orphans`), and temp scratch
  directory you created, unless the user explicitly asked to keep it running.
- Remove any temporary git worktree you created once its commits are pushed,
  merged, or discarded; if unmerged user-requested work remains there, keep it
  and report its exact path and diff.

## Questions, validation, and reporting

- Batch material questions and use established context instead of asking again.
- Run focused checks before wider gates, complete the authorized outcome through
  relevant validation, and repair any regressions caused by your change.
- Report the checkout/branch, actual check results (distinguishing pass, fail,
  unavailable, and blocked), and remaining limits. Distinguish prepared,
  applied, committed, pushed, and deployed states; when using another worktree,
  include its path and a reviewable diff.
