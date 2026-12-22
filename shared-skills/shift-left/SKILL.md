---
name: shift-left
description: Make a correction the user just gave stick, on every client, as one change they approve, on request.
---

# Make a correction stick

The user has just corrected you and does not want to repeat it. Turn the
correction into one lasting change that every client picks up, not a note in
one client's memory.

1. **Fix the mistake in front of you first**, within the task's existing
   authority.
2. **Will it come up again?** Yes for a command that will be run again, a habit
   of yours or a preference of the user. No for a slip tied to this one
   request: begin the reply with the line `NO RULE`, say why, and change
   nothing.
3. **Is it already a rule?** If the places below already hold it, begin with
   `NO RULE`, add nothing, and find out why it did not work.
4. **Does it pass the keep-test?** The same test `agents-md-modernizer` applies
   to every instruction line: specific, hard to work out, relevant often
   enough, and able to change what gets done. If not, `NO RULE`.
5. **Choose the scope.** Project: the facts and conventions of one repository,
   such as its commands, paths and design rules. Global: how the user wants any
   agent to behave in any repository, such as when to ask, how to report and
   what never to do. When unsure, choose project: a global line loads in every
   session.
6. **Choose the place**, the cheapest that works, within the scope:
   - project: a check inside the project (a test, lint rule or CI step), else
     the project's instruction file;
   - global: one line in the harness skill that owns the behaviour, else the
     working agreements as a last resort. The installed agreements and skills
     are links into the harness repository: change the file there and report
     its path. Offer a client hook only when asked; it works on one client and
     changes personal configuration.
7. **Propose and wait.** Begin with two lines, `Scope: project` or
   `Scope: global` (when unsure, `Scope: project (answer "global" to widen)`),
   and `Place: <path>`. Then show the exact change and name the check that
   would show it worked. Change nothing until the user says yes, then apply
   exactly that change. Write a rule with its reason, the reason being the
   correction. One correction makes one change: leave the text around it as it
   is. Never commit.

Calling this skill and approving the shown change is the user's explicit
request for that one edit, including an edit to the harness.
