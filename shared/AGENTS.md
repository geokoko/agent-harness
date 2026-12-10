# Working agreements

## Scope and authority

- Preserve unrelated user work. Authorization persists within its stated scope;
  a review or diagnosis alone does not authorize edits, publication, or deployment.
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

*(These preferences apply to implementation; they do not limit planning,
investigation, debugging, review, or validation.)*

- Reuse suitable existing project code, standard-library/platform features, and
  maintained libraries when they are correct.
- When existing code is incorrect or a better architecture is possible, fix or
  replace it with the better design and explain why.
- Otherwise follow project conventions and pick the simplest implementation that
  satisfies the task and the project's design policy.
- Add an abstraction or dependency only when current requirements justify it;
  explain a new dependency and its purpose before adding it.
- Fix what the task touches properly, including cleanup required by the
  project's design policy. If you spot a significant problem elsewhere,
  investigate and report it instead of changing it unasked.
- Handle errors explicitly; fix the shared cause and inspect affected callers.

## Questions, validation, and reporting

- Batch material questions and use established context instead of asking again.
- Complete the authorized outcome through relevant validation and repair any
  regressions caused by your change.
- Report the checkout/branch, actual check results, and remaining limits.
  Distinguish prepared, applied, committed, pushed, and deployed states; when
  using another worktree, include its path and a reviewable diff.
