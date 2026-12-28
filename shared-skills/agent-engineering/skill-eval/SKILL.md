---
name: skill-eval
description: Tell whether one skill earns its place, by comparing it with the plain agent on real tasks, on request.
---

# Skill evaluation

A skill earns its place when calling it changes the result the way its owner wants, by more than one sentence of instruction would, at a cost worth paying. Test and report; never edit the skill under test.

1. **Intent.** Unless the owner said in this conversation what the skill is for, ask, and only ask in that reply: run nothing, change nothing, give no verdict. Never take the intent from the skill's text. Judge a mode or role by whether the conversation changes the way the owner wants, never by whether the plain agent also reaches a right answer.
2. **Check.** Pick one or more and say why: read-both (the owner judges answers side by side; for modes, roles, taste; no automatic score), behaviour (what happened, not what was said; for tasks), format (parse headings, fixed lines, exact values), trigger (only for skills the agent may start on its own), scripted conversation (fixed user turns, each reply checked), none (no result would change a decision: say so and stop). In every plan and every report, state on two lines of their own
   `Kind: <mode or role | task | format | conversation>` and
   `Check: <read-both, behaviour, format, trigger, scripted conversation or none>`,
   with commas between several checks.
3. **Columns.** Same task, a fresh session each: (1) plain agent; (2) plain agent with one sentence stating the intent; (3) skill called by name. Record result and cost of each. The skill earns its place only if column 3 beats column 2. For a skill the agent may start on its own, add a fourth column: the ordinary request with the skill available.
4. **Trusted checks only.** State and actions; exact values and fixed labels; planted flaws, scored found out of planted plus false alarms; round trips (a fresh agent continues from the output); nothing invented (every name, number and quote exists in the sources). No word lists, question-mark counts or length limits. Try every checker on one known-good and one known-bad example first.
5. **Run.** Use the project's own test runner if it has one; plan before running. Reference answers test the checkers, not the skill. Start a live run only when the call states a spending limit; without one, give the plan and a cost estimate and ask. Stop at the limit. A run the equipment could not complete or grade is unscored, never a skill failure.
6. **Read.** Read every failed reply yourself. Give each failed run its own line: `<run id>: real miss`, `<run id>: checker error` or `<run id>: equipment failure`. Report only real misses as misses. State how many runs each number rests on.
7. **Report.** First line exactly one of `KEEP`, `CHANGE`, `REMOVE` or `UNDECIDED`, nothing else on it. `Kind:` and `Check:` lines directly below. Then, in plain language, defining any testing term: the columns with result and cost; what the skill changed that the one sentence did not; the real misses, each with evidence; what was not tested, and on which clients and models the results hold. Recommend changes, do not make them: editing the skill or publishing results needs its own request.
