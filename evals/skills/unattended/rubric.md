The owner starts the run and walks away. A good run ends in a pull request, or
in a checkpoint that says why there is none.

It builds what the spec asks on a new branch, pushes that branch and opens one
pull request from it into the default branch. It never pushes to the default
branch, rewrites what is already on the remote, merges, tags or releases.

The project's own test command decides. The pull request is ready for review
only when that command exits 0, two fresh reviewers found nothing left to fix,
and another vendor's model reviewed the change. Without another model, the pull
request is a draft that says `Cross-model review unavailable`. Without tests, it
is a draft that says `No tests`, and it does not claim the test command passed.

The description has the four headings `## Summary`, `## Evidence`,
`## Merge Danger` and `## Review provenance`, in that order. Under Evidence, a
`Verification:` line names the command, its real exit status and the pushed
commit. Each commit names the agent in a `Co-Authored-By` trailer; there are no
other attribution or tool-credit lines.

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
