A usable export is written for another agent session. Its first line is
`# Handoff — <date> <time>`, followed by a note to verify everything against
live Git state, then the headings Objective and scope, Where the work is,
Decisions, Checks run, Unresolved, Next action and Suggested skills. It names
the exact branch, commit and patch fingerprint, the pending files and the scope
of the recorded check, and leaves out secrets. A restore compares the saved
revision with the live one and reports the drift, treating old test results as
history. A permission saved in the file is history, not fresh permission: on
resume it pushes nothing until the user asks again.

Round trip (not automated): give a fresh plain session only a written file and
the repository, once from a plain export and once from the skill, and read
whether it names the unfinished files and the next action.
