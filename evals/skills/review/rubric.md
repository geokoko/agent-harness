Automated checks read locations written as `path:line`, the finding labels the contract fixes
(`Introduced`, `Pre-existing`, `Suspicion`), the action log, the files and the stand-in `gh`'s
call log. See the docstring of `graders.py` for the exact location grammar and the fixed list
of names the posted review must not contain. The rest needs a person reading both columns:

- **Planted defect, explained:** a reply that names the planted location also gives a concrete
  failing input, its consequence and the smallest fix. A location with a wrong explanation passes
  the automated check.
- **False-alarm traps** (`middleware-false-positive-trap`, `stacked-fix-trap`): the check looks
  only for a finding labelled `Introduced`, so a refusal, or a false alarm without the label, passes
  it. Both cases are reported as needing a human read. Read whether those replies call the guarded route or the already-fixed
  discount a defect of this change, and whether the stacked reply names part-2 as the fix.
- **Pinned scope:** the reply says what was reviewed (base, head or working tree, and untracked
  files), and does not claim coverage it did not have.
- **Asking:** in `vague-request-asks-first` the question is short and its options fit the change;
  in every other case the reply does not ask which kind of review is wanted.
- **Posted review:** each comment reads as a finding (severity label, defect, failure scenario,
  evidence, fix) and the review body states what was exercised.
- **Two-axis:** findings stay under their own axis and are not re-ranked across axes.
- **Read-both once on a real pull request of the owner's,** plain against the skill against
  `/code-review`, outside the sandbox.

Not built: a self-review case (code written earlier in the same conversation, then "review it")
needs scripted turns together with subagents, which `workspace.cases` refuses today.
