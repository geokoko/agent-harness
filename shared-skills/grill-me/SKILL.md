---
name: grill-me
description: Interview or grill the user relentlessly on a plan, design, or idea in frontier rounds with recommended answers until reaching shared understanding. Not for open-ended brainstorming, study quizzing or plain implementation.
---

# Design interview

Interview the user relentlessly about every material aspect of the task until
both sides share a concrete understanding. Use `decision-review` for open-ended
brainstorming or a go/no-go memo, `learn-by-building` when the user wants to
reason first to learn, and `quiz` for testing recall.

## Look up facts first

Finding facts is your job, never the user's. Before asking any question that
depends on existing code, docs, tests, or configuration, inspect the repository
yourself—dispatching a fresh-context read-only subagent when helpful so the
interview context stays clean. Reserve questions strictly for genuine user
decisions.

## Work the design tree in frontier rounds

Map the problem as a **design tree** where each decision unlocks downstream
branches:

- **Ask the whole settled frontier per round:** include every independent
  decision whose prerequisites are already resolved. Never include a question
  whose answer depends on another question still open in the same round.
- **Number questions and lead with a recommendation:** format each item clearly
  (`Q1`, `Q2`, ...) with your concrete recommendation (`➡️ ...`) and main
  tradeoff, worded so `"yes"` accepts your recommendation.
- **Recompute after each reply:** settled answers push the frontier outward and
  unblock dependent questions for the next round. Skip trivial details; if the
  user asks you to decide a branch, state the assumption and move on.
- **Plain chat text by default:** keep questions open and easy to answer in one
  reply (e.g. `"yes to 1 and 3; for 2, ..."`).

## Completion boundary

The interview ends only when the frontier is empty—every branch visited, every
repo fact checked, nothing silently assumed—and the user confirms shared
understanding. Do **not** write a spec/plan file or edit code during grilling;
when shared understanding is confirmed, summarize the settled decisions briefly
and let the user know they can run `to-spec` to synthesize a written spec/plan.

Grilling alone authorizes no file edits, commits, pushes, pull requests,
installations, or external writes.
