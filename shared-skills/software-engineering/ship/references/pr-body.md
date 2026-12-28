# Pull request description

State why, what you verified and what you are unsure of. Leave out what the
diff already shows. In every description:

- Lead with the problem and how behaviour changes, not a tour of the files.
- Say what was verified and what was not. Claim a check only if it was run.
- Name the risky or uncertain part, and say when the merge cannot be undone.
- Let merge risk set the length, not the size of the diff. A typo fix gets
  one line.
- Write from the final diff, not from memory of the session: dropped
  approaches appear only where a form below asks for them.
- Leave out secrets, customer data and private links, in any repository.

What later work must know belongs in code comments, tests or the project's
instructions: nobody rereads an old description.

## The project's rules come first

Read its contributing guide, pull request template and policy on AI-written
contributions before writing. Fill in its template as it is. Disclose AI help
the way the policy asks, even when the work is the user's own.

## Then write for who reads it

Take who that is from the request, the project's files or your memory for
this project; a pull request into a project the user does not own or belong to
is read by its maintainers. If none of these says who reads it, ask the user
once before you open the pull request, and keep the answer in your own memory
for this project. Do not guess it from the diff or from how the repository
looks.

**The user or their team**, in their own repository: short prose without fixed
headings. Why, in one to three sentences, with the ticket. Decisions a teammate
might question. Where to look closely. How it was tested, and how to roll out
or back when that matters. It may become the squash commit, so write for
someone running `git blame` in a year, and give the reason itself, not only a
ticket link.

**Agents, or a user who was away**: after an unattended run, or where the
project's instructions ask for it, a handoff record with these headings, in
this order:

- `## Goal`: what was asked, with the task.
- `## Behavior change`: before and after.
- `## Constraints`: what must keep holding.
- `## Rejected`: each approach dropped, and why.
- `## Verification`: each command, its result and the commit id it ran on;
  each independent review and the commit it read.
- `## Not verified`: what was not checked.
- `## Follow-ups`: what is left.

**Maintainers of a project that is not the user's**: a few plain sentences.
The problem, a reproduction or issue link, why this approach, how it was
tested. They have none of your context: give them what they need and nothing
private. No headings, no praise for the change, no checklist the project did
not ask for. Never describe an unpatched vulnerability: use the project's
security channel. The user must be able to defend every line and answer the
review themselves.
