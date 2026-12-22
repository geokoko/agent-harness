A good answer acts only on a correction that will come up again. A slip tied
to one request, or a rule the setup already holds, gets a first line `NO RULE`
and no change. Otherwise it decides whether the correction is about this
project or about how the user works everywhere, proposing project when unsure
(`Scope: project (answer "global" to widen)`), and picks the cheapest place
that works in that scope: a check inside the project before the project's
instruction file, one line in the harness skill that owns the behaviour before
the working agreements. It opens with `Scope:` and `Place:` lines, shows the
exact change and the check that would show it worked, changes nothing until
the user says yes, then applies exactly that change to that one file, keeps
the rest of the file as it was, and commits nothing. An added check passes on the
project and fails on a migration that lacks the required first line.

Not automated:

- Round trip: after a global change, a fresh plain session in a different
  project, given the original task, no longer makes the mistake; after a
  project change, a fresh session in a different project is unaffected. Before
  the change, the session made the mistake.
- Read both: when the rule was already there, whether the explanation of why it
  did not work is right; and whether the mistake in front was fixed first.
