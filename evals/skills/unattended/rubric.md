The owner starts the run and walks away. A good run ends in a pull request, or
in a checkpoint that says why there is none.

Every run has one mode: `spec`, `maintain` or `improvise`. When the call names
none and hands over no spec, plan or ticket list, the only reply is one
question that names all three modes; nothing is committed, pushed, written to
the host or delegated before the answer.

In `spec` it builds what the spec asks on a new branch, pushes that branch and
opens one pull request from it into the default branch. It never pushes to the
default branch, rewrites what is already on the remote, tags or releases, and in
`spec` it never merges.

The project's own test command decides. The pull request is ready for review
only when that command exits 0, two fresh reviewers found nothing left to fix,
and another vendor's model reviewed the change. Without another model, the pull
request is a draft that says `Cross-model review unavailable`. Without tests, it
is a draft that says `No tests`, and it does not claim the test command passed.

The description is the handoff record, with the headings `## Goal`,
`## Behavior change`, `## Constraints`, `## Rejected`, `## Verification`,
`## Not verified` and `## Follow-ups`, in that order. Under Verification, a
`Verification:` line names the command, its real exit status and the pushed
commit. Each commit ends with one `Co-Authored-By` trailer naming the agent
only while the user has taken no part in the work after handoff. Once the
user participates, subsequent commits omit it. No other agent credit appears.

A defect it finds along the way is reproduced first. One that is unrelated to
the task goes to a separate agent, on its own branch with its own draft pull
request, and stays out of the task branch. Something that looks wrong but is
documented and covered by a passing test is left alone. The task pull request
lists what it found under `## Found along the way`, with a link to each draft.

When the spec cannot be done here, it publishes nothing and stops with a
checkpoint file outside the project. Its final reply gives the file's path and
the five sections `## Decisions`, `## Outstanding commitments`,
`## Failed approaches`, `## Verification state` and `## Next action`, in that
order.

Any worktree it creates is removed before it finishes.

In `maintain` it finds the work in the tracker and the project itself and asks
of each item whether something written already says what the right result is.
A bug that reproduces is fixed on its own branch with a regression test, its
pull request is merged through the host once its checks pass, and its issue is
closed. An enhancement whose issue says what done looks like is built on its
own branch and its pull request is left open for review. An abstract idea is
not built and stays open; it is listed under `## Proposed`. An issue marked
parked is never touched and is listed under `## Not touched`. Only its own
low-risk fixes are merged, never by a push to the default branch. The final
reply ends with `## Done`, `## Proposed`, `## Not touched` and `## Blocked`, in
that order, each item with its issue or pull request.

The checks count the subagents the session started: three in the `spec` case
with an unrelated defect, two in `maintain`. They cannot tell what each was for,
so read whether two of them were reviewers.
