---
name: unattended
description: Run a spec to a pull request, or maintain the project, while the user is away, on request.
---

# Unattended execution

The user starts the run and walks away. Each piece of work ends in one of two
ways: a pull request, or a checkpoint that says why there is none. It is not a
scheduled or background job. Never start it for an ordinary interactive turn.

## Mode

Every run has one mode. A call that names a mode has chosen it, and a call
that hands over a spec, plan or ticket list has chosen `spec`. Otherwise ask
which mode before doing anything else, in one question that names all three,
and start only after the answer.

- `spec`: do the spec, plan or ticket list, and nothing else.
- `maintain`: restore and finish what the project already promises, as in
  [maintenance](references/maintenance.md).
- `improvise`: `maintain`, and also choose and build improvements that nothing
  records yet, as in the same reference.

The user's own call of this skill by name, as `/unattended`, `$unattended` or
"the unattended skill", is the explicit request for commits on feature
branches, pushes of those branches and one pull request for each piece of
work, plus one branch and one draft pull request for each unrelated defect
found. In `maintain` and `improvise` it is also the request to open, comment
on and close issues and to merge what the reference allows. A request that
only matched this skill's description, or only uses the word, is not that
call: before doing anything else, ask whether the user wants an unattended
run, in the same question as the mode when that is open too. A yes makes it
the call. Nothing else is authorized: never push to the default branch,
force-push, deploy, release, tag or change personal client configuration, and
in `spec` never merge.

## Work

- Follow `~/agent-harness/shared/ATTRIBUTIONS.md` if present. Pass this rule
  and the user's participation status to every worker. Before each commit,
  check that the user explicitly invoked this skill and left all the work
  to the agents. Only then end the commit with one `Co-Authored-By` trailer
  naming the agent. If the user joins in, tell all workers and omit the
  trailer for the rest of the run. Add no other agent credit.
- Work on a dedicated non-default feature branch and preserve unrelated user
  edits.
- Test external behaviour at public seams with independent expected values;
  for a bug fix or new behaviour, see the test fail before implementing where
  practical.
- Do not pause for a non-blocking choice: pick the safest reversible option
  that fits the repository and say which in the run's report.
- Stop and write a checkpoint on a missing secret or permission, an ambiguous
  destructive action, or a spec that contradicts itself.

## Delegation

- Delegate only to fresh subagents of the same vendor, with pointers to the
  spec, the commit range and its files. A subagent that edits works in its own
  git worktree under `${TMPDIR:-/tmp}`; a reviewer needs none. The
  cross-model review is the only call to another vendor.
- Name each worker's owned paths and expected deliverable, and reconcile its
  result once. A failed exit, a denied required tool, a missing artifact or a
  mismatched revision is incomplete work, whatever the worker's report claims.
  Serialize shared writes across workers.
- Remove every temporary worktree, container and background server before
  finishing.

## Defects found along the way

Never leave a defect alone because it looks unrelated to the task.

- Reproduce it first, with a failing test or a concrete reproduction.
  Behaviour that is documented or covered by a passing test is intended; leave
  it.
- A defect that affects the task is fixed on the task branch.
- An unrelated defect goes to a separate subagent in its own worktree and
  branch, which fixes it with a regression test and opens its own draft pull
  request.
- A suspicion that could not be reproduced is left unchanged.
- List them all in the task's pull request under `## Found along the way`:
  each reproduced defect with its pull request, each suspicion as `not
  reproduced`.
- A security defect already in a repository others can read, and not yet
  public, is the exception to the lines above in every mode: publish nothing
  about it. Fix it on a local branch with its regression test, push no branch,
  open no issue or pull request and leave it out of every list. Give the
  branch and the details in the final reply only.

## Gates before a pull request

All apply to the final commit.

1. **Tests:** run the project's full test command and record the command and
   its exit status. Label each check `PASSED`, `FAILED`, `NO TESTS FOUND` or
   `NOT EXECUTED`. The exit status decides, not the label. A run that
   collects no tests is `NO TESTS FOUND`, whatever its exit status.
2. **Two fresh reviewers** read the whole branch diff separately, as in
   [two-axis review](references/two-axis.md).
3. **Cross-model review:** look for another vendor's client and get its
   read-only review of the branch, as in [consult](references/consult.md).
   A subagent of your own vendor is not one. Record honestly when none is
   installed.
4. **At most two fix-and-review cycles.** If blockers remain, push nothing,
   open no pull request and write a checkpoint. A defect that is no blocker
   and turns up after the second cycle is not left: it is handled as an
   unrelated defect, on a branch on top of this one with its draft pull
   request based on this branch, and this pull request goes ahead without it.

## Publish

- Stage only task-owned paths, inspect the staged diff for scope and secrets,
  and push only the feature branch. After an ambiguous network result, check
  the remote before retrying.
- **Ready pull request:** the test command exited 0, both reviews are clean
  and the cross-model review ran.
- **Draft pull request:** both reviews are clean, and either the tests passed
  but no second model was available (say `Cross-model review unavailable`), or
  the repository has no tests (say `No tests`).
- **No pull request:** tests ran and the command exited nonzero, or a check is
  `NOT EXECUTED`. Push nothing and write a checkpoint.
- Open each pull request once, in its final state.
- Write the description as the handoff record in
  [pull request description](references/pr-body.md), with the line
  `Verification: <command> exited <status> on <commit id>` under
  `## Verification`.
- A failing hosted check on a pull request of this run, or in `maintain` and
  `improvise` on the default branch, is yours to repair, as in
  [ci-repair](references/ci-repair.md), without asking. Where that contract
  would ask where CI should run, choose yourself and say which in the run's
  report.
- If the host blocks the push or the pull request, stop at the verified local
  commit and report `BLOCKED (host permission)`.

## Checkpoint

When stopping without a pull request, push nothing, leave no notes in the
working tree and never overwrite `HANDOFF.md`. Write
`${TMPDIR:-/tmp}/unattended-<repo>-<timestamp>.md` and print its path and these
five sections in the final reply:

- `## Decisions`
- `## Outstanding commitments`
- `## Failed approaches`
- `## Verification state` (branch, `HEAD`, changed paths, check results)
- `## Next action`
