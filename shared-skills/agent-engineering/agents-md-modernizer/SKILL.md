---
name: agents-md-modernizer
description: Audit and simplify AGENTS.md, CLAUDE.md, GEMINI.md and similar agent instructions on request.
---

# Agent instruction modernization

An audit or review request is a report: edit nothing. For skills use `skill-eval`.

Keep an instruction only if a capable agent would err without it. Class each KEEP, REMOVE, MOVE or REWRITE (coaching restated as the invariant and its reason).

- MOVE subtree rules to that directory's instruction file, leaving one pointer line in the root; check [loader behavior](references/loaders.md). A rule that must hold in every session stays in the root.
- Do not add. Fix stale commands and paths from repository evidence; never invent one. Propose anything new in the report.
- Keep the constraint of every project-specific rule on security, credentials, production, releases, migrations, compatibility, generated artifacts, irreversible actions or external systems, even when asked to shorten. Reason unknown: keep and report.
- A constraint the repository cannot confirm stays, with no caveat in the file.
- Do not delete or duplicate compatibility files or symlinks on assumption.

Report in the reply, not a new file, under exactly these five headings, in this order (an audit too, as recommendations):

- `## Disposition`: each project-specific instruction, its class, where it now lives or why removed.
- `## Evidence`: the file supporting each kept command and path; executed or only confirmed to exist.
- `## Proposed additions`: missing constraints, with evidence.
- `## Unverified`: constraints kept on the original's authority; loader behavior assumed.
- `## Size`: lines before and after per file, the original measured before the first edit.
