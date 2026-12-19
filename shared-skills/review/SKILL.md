---
name: review
description: Report evidence-backed findings for explicitly requested reviews.
---

# Review contract

Infer the intended review from the request, selected artifact, and existing
context. If it remains unclear, ask what kind of review the user wants before
starting the substantive assessment—use the client's multiple-choice interface
when available, otherwise a short numbered menu (e.g., code correctness, UI/UX,
security, performance, or a broader review, plus custom/combined focus). Do not
silently run every specialist review. A clear request such as "review this diff
for security" needs no repeated selection question.

## Evidence and scope rules

- **Report only:** report findings without editing source unless fixes are also
  requested. Review grants no publication authority.
- **Pin exact scope:** identify the reviewed base, head, or working-tree diff,
  including relevant untracked files. Verify that the comparison base resolves
  and matches the requested scope; do not assume a branch named `main` or
  `master` exists. Disclose stale or unavailable evidence.
- **Check surrounding context:** verify claimed missing behavior through
  relevant callers, middleware, and generated constructs; grep absence alone is
  insufficient. For new enum/status/type values, trace sibling-value consumers
  outside the diff when they may depend on an exhaustive list.
- **Account for stacked work:** for a dependency stack, check descendants and
  relevant open-PR overlap before reporting an already-fixed defect. Deduplicate
  by failure claim and consequence, not by filename or title alone.
- **Structure each finding:** include located evidence, a concrete failure
  scenario, its consequence, and the smallest useful correction. Distinguish
  introduced defects, pre-existing problems, and unresolved suspicions. Skip
  tool-enforced style choices.
- **Ground coverage claims:** name actual tests and assertions; keep plausible
  but unreproduced concerns separate.

Read a reference only for the requested specialist objective:

- [Security and repository-history exposure](references/security.md).
- [Measured developer onboarding](references/devex.md).
- [Browser performance comparisons](references/benchmark.md).
- [Rendered UI evidence](references/visual.md).
- [Behavioral verification](references/behavior.md).

Order confirmed findings by impact, then state the validation performed and
remaining scope limits. No findings means no actionable defect was established,
not that correctness was proved. Ordinary review needs no panel, fixed number
of rounds, or repair phase. When the user asks to post findings to a GitHub pull
request, follow [GitHub pull request reviews](references/github-pr.md).

## Two-axis branch or PR review

When reviewing an implementation branch or PR against a spec or plan (including
pre-ship review after unattended work), run two fresh-context read-only
subagents in parallel on separate axes so neither masks the other:

- **Standards & Correctness:** repository conventions, caller/behavioral
  regressions, and judgment-call code smells (*Speculative Generality*,
  *Duplicated Code*, *Shotgun Surgery*, *Feature Envy*). Documented repository
  standards override heuristics; skip tool-enforced style.
- **Spec & Scope Compliance:** missing or partial requirements, unrequested
  scope creep, and behavior disagreeing with the spec (quoting exact spec
  lines). Skip this axis and say so when no spec or plan exists.

Report the two axes under separate headings (`## Standards & Correctness` and
`## Spec & Scope`) without reranking findings across axes.
