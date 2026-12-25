---
name: docs-update
description: Write or update project docs, release notes and migration guides.
---

# Documentation updates

Write the documentation the request names, from what the code does now. A
request only to explain or audit documentation gets an answer, not edits.

- When the user names one file, change only that file.
- Upgrade and migration notes go in the changelog and stay out of the README:
  the README says how the tool works now, the changelog what changed.
- Keep pending changes unreleased. Give a version or a date only when the
  project's release markers establish it; a merged branch, a passing test or
  the request itself does not.
