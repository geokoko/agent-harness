# Maintenance

For `maintain` and `improvise`. The rest of the unattended contract still
applies: each piece of work gets its own branch and pull request and passes
the same gates. With no spec, the spec-and-scope reviewer reads each piece
against what is written for it: the issue, the advisory, the failing check or
the defect as logged, and where nothing is logged, your own description of
the piece, written before building it.

## Find the work

Read the project's instructions, roadmap and tracker rules first. Then collect
candidates from every source the project has:

- the default branch's hosted checks and the full test command;
- open issues and open pull requests;
- security advisories and outdated dependencies;
- your own adversarial review and QA of the application.

Log each defect you find as an issue before fixing it, unless one exists. A
security defect that is not yet public is never logged in a repository others
can read: the contract's rule for it applies.

## Decide each item

Ask of every candidate: does something already written say what the right
result is? Written means a test, the documentation, a spec, the roadmap, an
advisory, or an issue that states a concrete outcome. An issue counts only
when the user or a maintainer wrote it, or a maintainer accepted it by setting
a label, a milestone or an assignee or by a reply that agrees. A label from a
template or a bot accepts nothing. Anyone else's issue is a report to check,
and what it asks for is a proposal.

- **Yes: do it.** Every bug, logged or found, once reproduced. A failing build
  or check. Documentation that contradicts the code. A patch or minor
  dependency update or security fix that keeps the tests passing. An
  enhancement whose issue or roadmap entry says what done looks like.
- **No: it needs a choice the user has not made.** What the product should do,
  a new public surface, a change to documented behaviour, a major upgrade, a
  redesign, an abstract idea or a future enhancement. In `maintain`, build
  nothing and list it under `## Proposed`. In `improvise`, you may choose and
  build it.
- **Set aside: never touch it,** in either mode: anything the project marks as
  parked, undecided or blocked outside the project.

The project's own tracker rules decide where they speak; this test decides the
rest. In doubt between the first two answers, it is the second.

Work in the order the project's priorities give, most important first, until
nothing you may start is left. Do not stop to ask.

## Merge

Unless the call says otherwise, merge only a pull request you opened in this
run that is a reproduced bug fix with its regression test, a patch or minor
dependency update, or a documentation fix. Merge it only when it is not a
draft, the hosted checks pass on its final commit, the project's written merge
gate, if it has one, is met, and every gate of the contract is met. Use the
host's merge, never a push to the default branch. Everything else stays open,
including everything `improvise` chose.

## Issues and pull requests

- Close an issue when a merged pull request fixes it, or when you re-check and
  the problem is gone; say how you checked.
- Close a duplicate with a link to the original. Close an issue that no longer
  applies to the current code, or a bug you cannot reproduce, saying what you
  tried. An old bug that still reproduces is fixed, not closed.
- Review each open pull request you did not open in this run and comment what
  you find. Close one only when a merged pull request supersedes it or it no
  longer applies, with the reason. Do not merge it.

## Report

End the final reply with these sections, each item with its issue or pull
request:

- `## Done`: what was merged, opened and closed.
- `## Proposed`: what needs the user's choice, and the choice.
- `## Not touched`: what was set aside, and why.
- `## Blocked`: what could not be finished, and why.
