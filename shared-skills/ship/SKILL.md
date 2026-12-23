---
name: ship
description: Handle explicitly authorized commits, pushes and pull requests.
---

# Publication contract

Match actions to existing authorization. Readiness requests are read-only;
pushing an existing commit means that exact commit. Creating a PR does not
authorize merging or deployment. This skill grants no execution permissions.
The user's explicit no-ship boundary remains in force until they request the
particular commit, push, PR change, merge, deployment, or installation.

Inspect the actual diff and relevant surrounding code, including uncommitted
and new files. Record checks actually run and unavailable integration coverage.
A blocking finding stops publication: report it, and change the content only
when asked. If a review was requested, record the reviewed revision/diff and
whether later edits affect its findings.

Use the requested branch, remote, and protocol. Do not silently rebase, merge
the base, force-push, or publish from the default branch. Preserve unrelated
changes; stage only the intended paths or hunks and inspect the staged diff.
Exposed secrets, unclear publication scope, or relevant failing required checks
block publication. So does a rule of the project against AI-written
contributions: read its contributing guide and its policy on them before
publishing, and where the rule forbids this contribution, publish nothing and
tell the user. Report reproduced baseline failures separately.

Check remote state after an ambiguous network result before retrying a push or
PR creation. Reuse the existing PR when appropriate. Write the PR description
for whoever will read it, as in
[pull request description](references/pr-body.md).

The work is the user's unless they say it is the agent's: add no
`Co-Authored-By` trailer, and write the commit message and the PR in the first
person as the user, never referring to them in the third person. When they say
it is the agent's, end each commit message with a `Co-Authored-By` trailer
naming the agent, using the client's own trailer when it has one. In both
cases add no tool-credit line, such as `Generated with`, to a commit message
or PR description.

Report exact branch/commit and the resulting publication state. A prepared
patch, local commit, successful push, open PR, passing hosted CI, and deployed
revision are different outcomes; claim only those actually verified.
