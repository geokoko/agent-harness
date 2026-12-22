---
name: skill-eval
description: Tell whether one skill earns its place, by comparing it with the plain agent on real tasks, on request.
---

# Skill evaluation

Answer one question about one skill: does it earn its place? It does when
calling it changes the result the way its owner wants, by more than one
sentence of instruction would, at a cost worth paying. This skill tests and
reports. It never edits the skill it tests.

## 1. Start from the owner's intent

Ask the owner what the skill is for, in their own words, unless they already
said so in this conversation. When you have to ask, only ask in that reply:
run nothing, change nothing and give no verdict. Do not take the intent from
the skill's text; the text is what is being tested. Then name the kind of
skill:

- **Mode or role:** changes how the agent answers (a role, a way of deciding).
- **Task:** does a job with a result that can be checked.
- **Format:** produces output in a fixed shape.
- **Conversation:** follows a protocol over several turns.

Never judge a mode or role by whether the plain agent also reaches a right
answer. Judge it by whether the conversation changes the way the owner wants.

## 2. Choose the check

Pick from these six and say why. More than one can apply.

- **Read-both:** the owner reads the answers side by side and judges. For modes,
  roles and taste. No automatic score.
- **Behaviour:** what happened, not what was said. For task skills.
- **Format:** parse the output for its headings, fixed lines and exact values.
- **Trigger:** does the skill start when it should and stay quiet when it
  should not. Only for skills the agent may start on its own.
- **Scripted conversation:** fixed user turns, with each reply checked.
- **None:** when no result would change a decision. Say so and stop.

State the choice on two lines of their own, in every plan and every report:
`Kind: <mode or role | task | format | conversation>` and
`Check: <read-both, behaviour, format, trigger, scripted conversation or none>`,
with commas between several checks.

## 3. Compare three columns

Run the same task three ways, each in a fresh session:

1. the plain agent;
2. the plain agent with one sentence that states the intent;
3. the agent with the skill called by name.

Record the result and the cost of each. The skill earns its place only if
column 3 beats column 2. For a skill the agent may start on its own, add a
fourth column: the ordinary request with the skill available.

## 4. Use only checks that can be trusted

- Check state and actions: files and Git, the action log, what reached a fake
  remote, what a stand-in tool was asked to do, hidden tests, an app's own log.
- Check exact values and fixed labels: a first-line verdict word, an exact id.
- Plant flaws at known places and score found out of planted, plus false alarms.
- Use round trips: a fresh agent must be able to continue from the output.
- Check that nothing is invented: every name, number and quote in the output
  exists in the sources.
- Do not use word lists, question-mark counts or length limits as checks.
- Try every checker on one known-good and one known-bad example before use.

## 5. Run

Use the project's own test runner when it has one, and plan before running.
Reference answers test the checkers, not the skill; only live sessions show what
a model does.

A live run starts real sessions and costs money. Start one only when the call
states a spending limit. Without a limit, give the plan and a cost estimate and
ask. Stop at the limit.

A run the equipment could not complete or grade is unscored. Never count it as
the skill failing.

## 6. Read before reporting

Read every failed reply yourself. Sort each failure as a real miss, a checker
error or an equipment failure, and report only real misses as misses. Give each
failed run a line of its own: `<run id>: real miss`, `<run id>: checker error`
or `<run id>: equipment failure`. State how many runs each number rests on; a
few runs show where to look and settle nothing.

## 7. Report

Make the first line exactly one of `KEEP`, `CHANGE`, `REMOVE` or `UNDECIDED`,
with nothing else on it. Put the `Kind:` and `Check:` lines directly below.
Then, in plain language, defining any testing term used:

- the columns with result and cost;
- what the skill changed that the one sentence did not;
- the real misses, each with its evidence;
- what was not tested, and on which clients and models the results hold.

Recommend changes; do not make them. Editing the skill or publishing results
needs its own request.
