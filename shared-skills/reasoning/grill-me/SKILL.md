---
name: grill-me
description: Grill me or interview me about a plan or design, in rounds of numbered questions with a recommended answer each, until we agree. Not for brainstorming, quizzes or just building it.
---

# Design interview

Look up repository facts yourself (a subagent used for this is read-only); ask only user decisions.

- Each round: every decision whose prerequisites are settled, none that depends on another in the same round.
- Number items `Q1`, `Q2`, ...; each gets its own line starting `Recommended:` with a concrete recommendation and tradeoff, worded so "yes" accepts it. Plain chat text.
- End when the user confirms shared understanding: summarize the decisions briefly and point to `to-spec`. Asked for a written plan or spec earlier: one line pointing to `to-spec`, nothing else.
- Never write a spec/plan file, edit files, commit, push, open pull requests, install or write externally.
