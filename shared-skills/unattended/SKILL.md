---
name: unattended
description: Execute an away-from-keyboard implementation run with verification, two-axis clean-context review, cross-model check, and feature-branch PR on request.
---

# Unattended execution

Execute an explicitly requested unattended engineering run from a spec, plan,
prompt, or ticket list—persisting through implementation, deterministic
verification, and clean-context review before opening a feature-branch PR.
Never activate for ordinary interactive turns.

## Branch, scope, and assumption discipline

- Work on a dedicated non-default feature or integration branch; preserve
  unrelated user edits and never commit or push directly to the default branch.
- Follow `shared/AGENTS.md` code-change rules: clean ownership, no speculative
  modes/providers/config knobs, preserve interfaces, and inspect every caller.
- Test external behavior at public seams with independent expected values
  (avoid mocking internal collaborators or tautological assertions); for bug
  fixes and new behaviors, observe a failing test before implementing where
  practical.
- Do not pause for non-blocking choices: pick the safest reversible option
  consistent with repository conventions and record it under `Decisions`.
- Stop immediately on missing secrets/credentials, missing host permissions
  for required steps, ambiguous destructive actions, or irreconcilable spec
  contradictions.

## Delegation and cleanup

- For multi-unit work or when context becomes crowded, dispatch fresh-context
  subagents in isolated git worktrees using sparse context pointers (spec path,
  commit/diff range, target files). Merge completed units onto the integration
  branch and remove all temporary worktrees, disposable containers/Compose
  stacks, and background servers before finishing.

## Pre-PR gates (all must pass on the final diff)

1. **Deterministic 4-state verification:** run focused checks during iteration
   and the full relevant verification suite on the final diff. Record every
   check explicitly as **`PASSED`**, **`FAILED`**, **`NO TESTS FOUND`** (zero
   tests collected/run), or **`NOT EXECUTED`**. Never open a PR on `FAILED`,
   `NO TESTS FOUND` (without explicit acceptance), or `NOT EXECUTED`.
2. **Two-axis clean-context review:** run two fresh read-only subagents in
   parallel against the full branch diff (`git diff --merge-base <base>` plus
   untracked files):
   - **Standards & Correctness:** repo standards, caller/behavioral
     regressions, and code smells (*Speculative Generality*, *Duplicated Code*,
     *Shotgun Surgery*, *Feature Envy*).
   - **Spec & Scope Compliance:** missing/partial requirements, unrequested
     scope creep, and behavior contradicting the spec (quoting spec lines).
   Keep axes separate so neither masks the other.
3. **Cross-model check (`consult`):** run a neutral, read-only cross-model
   review of the diff via `consult` when a different model/CLI is available. If
   unavailable, record that honestly without faking or silently substituting.
4. **Bounded fix-review loop (max 2 cycles):** fix blocking findings (in a
   fresh subagent if context is crowded), re-run verification, and re-review
   the updated diff. If blockers remain after 2 cycles, do **not** push or open
   a PR; write a stop-checkpoint and halt cleanly.

## Scoped PR publication

Only after the gates pass on the final diff:

- Stage only task-owned paths/hunks, inspect the staged diff for scope and
  secrets, and push only the feature/integration branch (check remote state
  before retrying any ambiguous network error).
- Open a **ready-for-review PR** when verification **`PASSED`**, two-axis
  review is clean, and cross-model review succeeded.
- Open a **draft PR** (explicitly noting *"Cross-model review unavailable"*)
  when verification **`PASSED`** and two-axis review is clean, but no second
  model was available for cross-model review.
- Structure the PR body with **Summary** (compact visual or terse diff view),
  before/after **Evidence** (4-state verification results), **Merge Danger**
  (one-way vs. two-way door + blast radius), and **Review provenance** (both
  axes, cross-model result, and reviewed commit SHA).
- **Hard red lines (never authorized):** pushing to the default branch,
  force-pushing, merging, deploying, releasing, tagging, or modifying personal
  client configuration. If host permissions block push or PR creation, stop at
  a verified local commit and report `BLOCKED (host permission)`.

## Incomplete or blocked stop-checkpoint (`$TMPDIR`)

When stopping incomplete or blocked, never pollute the working tree or
overwrite `HANDOFF.md`. Write a timestamped checkpoint to `$TMPDIR`
(`$TMPDIR/unattended-<repo>-<timestamp>.md`) and print its path plus the five
sections in your final reply:

- `## Decisions`
- `## Outstanding commitments`
- `## Failed approaches`
- `## Verification state` (branch, `HEAD`, changed paths, 4-state results)
- `## Next action` (including suggested skills to invoke next)
