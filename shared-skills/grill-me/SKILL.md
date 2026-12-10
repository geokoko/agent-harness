---
name: grill-me
description: Interview the user one question at a time with a recommended answer to resolve every design decision before writing a plan or spec. Use when the user asks to be grilled or interviewed to align on a plan or design; not for open-ended brainstorming, study quizzing, or plain implementation requests.
---

# Design interview

Interview the user about every material aspect of the task until both sides
share a concrete understanding, then write the agreed plan and report what was
decided. Use `decision-review` for open-ended brainstorming or a go/no-go memo,
`learn-by-building` when the user wants to reason first to learn, and `quiz` for
testing recall.

## Explore before asking

If a question can be answered from the repository, read the code, docs, tests,
or configuration instead of asking. Inspect existing constraints, conventions,
and call sites first so every question targets a genuine decision rather than a
fact you could verify.

## Walk the design tree

- **One question at a time:** ask a single focused question per turn; never dump
  a multi-question questionnaire.
- **Resolve dependencies in order:** settle top-level scope, constraints, and
  boundaries before drilling into branches that depend on them.
- **Recommend an answer:** lead every question with your concrete recommendation
  and the main tradeoff behind it.
- **Use native choice UI:** use the client's multiple-choice question interface
  when available (recommended option first); otherwise show a short numbered
  menu that accepts free-text answers.
- **Keep it proportionate:** skip settled context and trivial implementation
  details. If the user says to decide a branch, record the chosen assumption and
  move on.

## Write the plan and report

When the design tree is resolved, deliver both outputs and wait for approval
before implementing:

1. **Write or update the structured plan/spec file** covering the objective,
   scope and exclusions, resolved decisions and rationales, remaining
   assumptions, concrete increments, and validation criteria:
   - Update the named or existing plan document, or follow the project's
     established plan convention.
   - Otherwise use the client's native plan or artifact mechanism when
     available, or ask once for a destination path.
   - Never drop an unrequested file into a repository whose instructions forbid
     stray docs, and never commit the plan file unless requested.
2. **Post a concise report in chat** explaining what was decided across the
   interview, the key tradeoffs and open assumptions, and the plan file path.

Grilling alone authorizes no code edits, commits, pushes, pull requests,
installations, or external writes. Wait for explicit approval before moving to
implementation.
