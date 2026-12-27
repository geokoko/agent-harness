---
name: ship
description: Handle explicitly authorized commits, pushes and pull requests.
---

# Publication contract

Do only what the user asked for: each commit, push, PR change, merge,
deployment or installation needs its own request, and an explicit no-ship
boundary holds until then. Readiness requests are read-only. Pushing an
existing commit means that exact commit. A PR does not authorize merging or
deployment.

- Use the requested branch, remote and protocol. Never silently rebase, merge
  the base, force-push or publish from the default branch. Preserve unrelated
  changes: stage only intended paths; inspect the staged diff.
- Publish nothing and report on: a blocking finding (fix only when asked),
  exposed secrets, unclear scope or failing required checks.
- Read the project's contributing guide and its policy on AI-written
  contributions before publishing; where a rule forbids this contribution,
  publish nothing and tell the user.
- After an ambiguous network result, check the remote before retrying.
- PR description: as in [pull request description](references/pr-body.md).
- No `Co-Authored-By` trailer and no tool-credit line such as `Generated with`;
  write commit bodies and PR descriptions in the first person as the user,
  never referring to them in the third person. Titles and commit subjects
  follow the project's style, else a short imperative summary (`Fix ...`, not
  `I fix ...`). A project policy asking for AI disclosure comes first.
- Report exact branch/commit and only the outcome verified: local commit, push,
  open PR, passing hosted CI and deployed revision are different.
