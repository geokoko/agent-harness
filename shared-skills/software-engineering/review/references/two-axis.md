# Two-axis review

Run two fresh-context read-only subagents in parallel on the full branch diff
(`git diff --merge-base <base>` plus untracked files), one per axis, so neither
masks the other:

- **Standards & Correctness:** repository conventions, caller and behavioural
  regressions, and judgment-call code smells (*Speculative Generality*,
  *Duplicated Code*, *Shotgun Surgery*, *Feature Envy*). Documented repository
  standards override heuristics; skip tool-enforced style.
- **Spec & Scope Compliance:** missing or partial requirements, unrequested
  scope creep, and behaviour disagreeing with the spec (quoting exact spec
  lines). Skip this axis and say so when no spec or plan exists.

Report the two axes under separate headings (`## Standards & Correctness` and
`## Spec & Scope`) without reranking findings across axes.
