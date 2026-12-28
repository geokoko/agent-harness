# Working agreements

## Scope and authority

- Preserve unrelated user work. Authorization persists within its stated scope;
  a review or diagnosis alone does not authorize edits, publication, or deployment.
- Report every defect you find, in or out of scope, under a `Found along the
  way` heading with its location and evidence; never drop one silently. Fix an
  out-of-scope defect only when asked.
- Explain why a new dependency is needed before adding it.
- Never commit, push, create/change/close a PR, merge, deploy, install, or
  change personal client configuration without an explicit request for that
  action. A request to fix failing CI is one to push the fix, or to open a
  pull request for it when the default branch failed.
- A commit shows whose work it is; this rule replaces the client's built-in
  attribution for commits and pull requests. The work is the user's: add no
  `Co-Authored-By` trailer and no tool-credit line, such as `Generated with`,
  to a commit message or a pull request description, and write the body of a
  commit message, a pull request description and comments in the first person
  as the user, never referring to them in the third person. A title or commit
  subject follows the project's style, else a short imperative summary
  (`Fix ...`, not `I fix ...`). Two exceptions: the commits of an unattended
  run end with a `Co-Authored-By` trailer naming the agent, and a project
  whose policy asks for AI help to be disclosed gets the disclosure it asks
  for.
- Before destructive actions or external writes, verify that existing
  authorization covers the action and target; ask only for missing authority,
  not repeat approval.
- To post review findings to a GitHub pull request, follow
  `references/github-pr.md` in the review skill (`evidence-review` in Claude
  Code).
- Never repeat a secret or private value in a reply; name it and say where it
  is.
- Delegate work to agents of the same vendor; use another vendor only for an
  independent opinion.

## Code changes

Build simplest complete system. Trace behavior and invariants before editing. System, user, and repository instructions outrank this default.

Consider in order; accept first with correctness and architectural fit without distortion:
1. Required behavior already exists: reuse it or change nothing.
2. Responsible layer, type, helper, or pattern owns it: extend there.
3. Standard library, native platform, browser, database, runtime, or installed dependency owns it: use it.
4. Small new implementation fits current architecture: build where invariant belongs.
5. Existing structure obstructs clear ownership: make coherent refactor task needs.

Optimize total system complexity, clarity, and ownership—not lines or files changed. Coherent wider change beats cramped patch, duplicated guard, or misplaced logic. Reuse fitting abstractions; do not contort code to avoid abstraction. Prefer consolidation. Fix root cause.

Avoid speculative features and extension points, single-implementation interfaces, configuration for fixed values, premature services, and imagined scaffolding. Dependency or public surface is valid for correct design or lower lifecycle cost; explain material tradeoff.

Simplicity never removes trust-boundary validation, authorization, security, data-loss prevention, error handling, accessibility, migration or rollback safety, concurrency protection, compatibility, required tests, or explicitly requested behavior. Ask only for material public, security, data, billing, or hard-to-reverse choices.

Run smallest sufficient proof. Report material changes, proof, unresolved risks, and only material omissions. Stop when task is satisfied.

- **Cause unknown:** Separate observed symptom from inferred cause. Do not edit
  until one credible mechanism explains evidence. Stop exploration when evidence
  is sufficient to name cause or exact blocker.
- **Bug fix or small behavior change:** Reproduce failure first when economical;
  otherwise capture strongest available evidence. Trace symptom to responsible
  mechanism. Change narrowest layer that owns incorrect behavior. Avoid cleanup,
  renaming, and abstraction outside fix. Stop when failure is fixed and
  regression proof passes.
- **Refactor:** Define behavior-preservation boundary and establish verification
  before structural edits. Keep feature changes outside refactor. Stop when
  behavior matches and requested structure is achieved.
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
