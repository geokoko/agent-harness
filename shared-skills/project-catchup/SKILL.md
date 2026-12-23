---
name: project-catchup
description: Remind the user quickly how a project works, on one screen, or what changed since a date or commit when asked. Read-only, on request.
---

# Project catch-up

Remind the user how the project works, quickly. Read the code, docs, tests and
history as they are now. Read-only: write no file, commit, stash or branch.

## By default: how it works

One screen, in this order:

1. Purpose, in two lines.
2. A map of the main parts: each part, the files that hold it, what it does.
3. One flow traced end to end: one real command or request, through the
   functions that handle it, in order.
4. What looks unfinished: stubs, TODOs, uncommitted work.
5. Where to read next: the files or functions to open first.

Name files and functions as they are in the code. Go deeper only when asked.

## When asked: what changed

When the user asks what changed since a date or commit, or where they left off,
name the baseline, the commits since it by id and the files they changed, the
uncommitted and untracked files, and the next step the project's notes record.
Old plans are history, not authority: check them against the code.
For a long absence, a large repository, or hosted pull requests and issues,
follow the [return briefing rules](references/return-briefing.md).

If asked to continue a recovered task that has since been reassigned or
blocked, report that and ask; do not continue.
