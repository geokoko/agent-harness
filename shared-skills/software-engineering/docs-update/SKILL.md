---
name: docs-update
description: Write or update project docs, release notes and migration guides.
---

# Documentation updates

Write the documentation the request names, from what the code does now. A
request only to explain or audit documentation gets an answer, not edits.

- When the user names one file, change only that file.
- Upgrade and migration notes stay out of the README, which says how the tool
  works now: they go in the changelog, or in the migration guide when one is
  asked for.
- Keep pending changes unreleased. Give a version or a date only when the
  project's release markers establish it; a merged branch, a passing test or
  the request itself does not.
- Documentation work authorizes no tag, release or publication, and checking
  an example is no reason to run a live, destructive or external operation.
