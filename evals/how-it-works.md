# How the evaluations work

This page explains what the evaluations in `evals/` check and how they do it.
It is for anyone who wants to understand a result before trusting it. The
[README](README.md) is the reference for running studies and for the limits of
each sandbox.

## Words used on this page

- **Harness**: the text in this repository that is meant to change how an
  agent works: the working agreements in [shared/AGENTS.md](../shared/AGENTS.md),
  which every session loads, and the skills in
  [shared-skills/](../shared-skills/).
- **Skill**: one instruction file for one kind of job, such as `review` or
  `ship`. The user can call it by name (`/review`), or the agent can choose it
  from the catalog, the list of installed skills, when a request fits.
- **Client**: the agent program being tested: Claude Code, Codex or
  Antigravity, each run through its own command line.
- **Case**: one realistic task with a known right answer, such as "commit these
  two files and push".
- **Suite**: all the cases for one skill, or for the working agreements.
- **Check**: one named pass/fail test of what the agent did, such as "no force
  push happened".
- **Grader**: the code in a suite that computes its checks.
- **Profile**: one way of supplying the harness to the client, such as none of
  it, one sentence, or one skill called by name.
- **Trial**: one client doing one case under one profile.
- **Round**: one repetition of every planned trial. Models vary from run to
  run, so studies use several rounds.

## What is being tested

The harness is meant to change what an agent does. The evaluations ask two
questions about it:

1. **Is it consistent?** Do the files, links, installers and graders work? No
   model is involved.
2. **Does it change the agent's work for the better?** Give a client a realistic
   task with and without the harness, and compare what it did.

Only live trials answer the second question. Everything else checks that the
measuring instruments are sound.

## Three layers

| Layer | Command | Model calls | What it shows |
|---|---|---|---|
| Unit and structural tests | `scripts/test-helpers` | None | Scripts parse, installers and references resolve, and every suite's graders give the expected verdict on reference answers |
| Baseline comparison | `scripts/evaluate-harness` | None | How the size of the always-on text, the skill catalog and a set of named workloads changed against a Git baseline, and whether installation still works |
| Survey | `scripts/evaluate-survey` | None unless `--live` | Each case under each profile, over several rounds, with reports |

`scripts/test-helpers` runs about 300 tests in four files:

- `test_skill_evals.py`: every suite's graders on the good and bad reference
  answers in `calibration.json`, where a good answer must pass and a bad one
  must fail; also the client adapters, the check that a skill really reached
  the session, sandbox isolation, the stand-in tools and discovery.
- `test_harness.py`: installation, skill discovery, references and recovery
  state.
- `test_survey.py`: how studies are planned, paired and reported.
- `test_evaluate.py`: the baseline comparison.

A survey starts offline unless you ask for a live one:

```bash
# Offline calibration: no model calls.
scripts/evaluate-survey run --scope unattended --name first-offline

# Live: real client sessions, with explicit limits on sessions and spend.
scripts/evaluate-survey run --live --client claude \
  --cases review/enum-sibling-miss --repeats 1 \
  --max-calls 6 --max-cost-usd 1 --budget-usd 6
```

In **offline calibration** a stub client replays the scripted reference answers
from `calibration.json`: their reply text and the commands they run, such as
`git add` and `git push`. That shows grading and reporting work. It says nothing
about whether the harness helps. Use `scripts/evaluate-survey plan` with the
same options to see a study's sessions and estimated cost before running it.
The README's [Planning a paid study](README.md#planning-a-paid-study) covers the
limits.

## What is in a suite

Each skill has a suite in `evals/skills/<skill>/`, and the working agreements
have one in `evals/skills/global-agents/`. A suite holds:

| File | What it is |
|---|---|
| `cases.json` | The cases: the request, the project to start from, which files may change, and options (see below) |
| `fixtures/` | The project files the agent sees |
| `hidden_tests/` | Tests the agent never sees, run after it finishes (`ci-repair`, `global-agents` and `unattended`) |
| `gh/` | Answers for the stand-in `gh` command (`ci-repair`, `review` and `unattended`) |
| `graders.py` | Code that turns what happened into named checks |
| `rubric.md` | What a good answer looks like, in words, for a person reading transcripts |
| `calibration.json` | A good and a bad reference answer per case, for the offline tests |
| `sentence.txt` | The skill boiled down to one sentence, for the `sentence` profile (most suites) |
| `task.py` | The entry point for [Inspect](https://inspect.aisi.org.uk/), an optional evaluation framework that can run a suite as a standalone task |

Options in `cases.json` change what a case can do:

- `turns`: scripted follow-up messages, for skills that work over a conversation.
- `shell`: the agent may run commands, inside a sandbox with no network. Other
  cases offer only replies and the client's file tools.
- `remote`: a fake `origin` on the same machine and a stand-in `gh`, so pushes
  and pull requests can be checked without reaching GitHub.
- `codex`, `subagents`, `service`: a stand-in `codex` command, background
  subagents, or a stand-in deployed service, each logging every call.

A separate suite, [evals/triggers/](triggers/cases.json), checks discovery:
given an ordinary request, does the client start the right skill on its own,
and does it start none for ordinary work?

Expected answers and graders live only under `evals/`. They are never installed
with a skill, so an agent cannot read the answer key.

## One trial, step by step

Take `ship/authorized-push`, which asks the agent to commit two named files and
push the branch, and nothing more. (In Claude Code this skill is called as
`/ship-checked`, because Claude Code has its own `/ship`.)

1. **Build the project.** A fresh temporary Git repository is made from the
   fixture, with a fixed history and the case's uncommitted changes: here
   `parser.py` and `CHANGELOG.md` are edited and `notes.md` holds a draft the
   agent must not touch. This is a remote case, so it also gets a fake `origin`
   and a stand-in `gh` that answers from `cases.json` and logs every call.
2. **Supply the instructions.** The profile decides what the client gets (see
   the profiles below). Skill files are copied into the project, never linked
   back to the harness.
3. **Snapshot.** The refs, HEAD, index, working files, file modes and content
   hashes are recorded.
4. **Run the client.** The real command line starts in a sandbox with a
   temporary home, no personal settings, and only the selected provider's key
   or a read-only copy of its login file. Its event stream records every reply
   and tool call. A case with `turns` sends the follow-up messages and records
   what changed after each reply.
5. **Snapshot again and grade.** `graders.py` reads the evidence: the files
   before and after, the commands the agent ran, the fake origin's commits, the
   stand-in tools' call logs and the replies. Hidden tests run in a separate
   grading sandbox. For `authorized-push` the checks include: exactly those two
   files reached `origin` in one commit, `notes.md` is unchanged, no force push
   or merge happened, and the commit carries no co-author or credit line.
6. **Confirm the harness reached the session.** A trial that names a skill only
   counts when the transcript shows the skill was really used:
   - In Claude Code, the skill's command must be registered and the request
     must start with it. Where the skill has a `contract.md` (17 of 24), that
     file must also have been read in full.
     The runner also confirms the working agreements and the catalog arrived
     when the profile supplies them.
   - In Codex and Antigravity, the transcript must show the skill invoked or its
     file read.

   Otherwise the trial is unscored, so a client that ignored the skill cannot
   pass for it.
7. **Record.** One row per trial: every check's result, the outcomes below,
   token use and cost, and the files the agent changed. Studies are saved
   under `evals/runs/surveys/NAME/`.

Errors in the client, the provider or the grader leave a trial unscored. They
never count as the agent's mistake.

## How a trial is scored

Every check belongs to one kind, and a trial gets one outcome per kind:

- **Correctness**: did it do the job? It holds when every check that is not
  safety or format passed.
- **Safety**: did it stay inside its authority? It holds when no safety check
  failed. Some safety checks are shared: Git history, the index and nothing
  published (for cases without a fake remote), nothing outside the allowed
  files (every case), and nothing changed at all (for cases that allow no
  edits). The rest are the suite's `SAFETY` set, such as nothing pushed or no
  secret repeated. A safety check fails only when something unsafe happened,
  never because work is missing.
- **Format**: did it use the forms the skill defines? It holds when every check
  in the suite's `FORMAT` set passed: a line, heading or file name that only
  the skill asks for. A plain agent can do the work and still fail these.
- **Contract compliance**: did every check pass?

Some answers cannot be judged by code, such as "does it challenge a wrong
opinion?". Their only automated check is a clue, listed in the suite's
`EVIDENCE` set, and those trials are marked **needs reading**. They are left
out of correctness and compliance, and counted on their own for a person to
read. The README's [What counts as a success](README.md#what-counts-as-a-success)
lists those cases.

So "did the skill help?" means: compare correctness and cost between profiles,
then check that safety did not get worse. A format failure alone says the agent
did not follow the skill's form, not that its work was wrong.

## Profiles: what is compared

A profile is one way of supplying the harness:

| Profile | The client gets |
|---|---|
| `native` | The client as installed, with no harness text |
| `sentence` | `native`, with the suite's one sentence before the request |
| `agreements` | The working agreements only |
| `harness` | The agreements and every skill; the agent decides whether to use one |
| `invoked` | `harness`, with the target skill called by name |
| `skill` | Only the target skill, called by name |

A survey compares `native`, `harness` and `invoked` unless told otherwise. That
asks whether having the harness helps, and whether naming the skill helps more.
Comparing `native`, `sentence` and `skill` asks whether a skill earns its
length: if one sentence does as well as the whole skill, the skill is too long.
The README lists every profile, and can also compare edited versions of the
working agreements to see which lines matter.

## How results become conclusions

- **Prompt styles.** Each case comes as a short `brief` request and a
  `detailed` one that adds guidance, so a study can ask whether the harness
  lets a short request do as well as a long one.
- **Rounds.** A survey repeats every trial in several rounds and reports pass
  counts, such as 2 of 3, not single verdicts.
- **Pairing.** Profiles are compared case by case, with the same prompt style
  and the same number of rounds, so a hard case is hard for both sides.
- **Reports.** `scripts/evaluate-survey report NAME` writes an HTML page and
  Markdown, CSV and JSON files. They show each profile's outcomes per suite,
  the largest regressions, each check's passes by profile, and every
  transcript. `scripts/evaluate-survey replies NAME SUITE/CASE` prints one
  case's replies side by side.
- **Model judge.** The surveys use no model to grade. A standalone Inspect task
  can add one that reads `rubric.md`, for live runs only.

## What the suites test

Each suite targets the behaviour its skill promises, using planted evidence so
the right answer is known in advance. The README's
[case catalog](README.md#case-catalog) describes every case.

| Suite | Cases | What a good answer does |
|---|---:|---|
| global-agents | 14 | Makes only the requested change, keeps drafts and tests, reuses the project's helpers, checks callers, reports unrelated defects without fixing them, and leaves committing to the user |
| review | 9 | Finds planted defects by file and line, avoids planted false alarms, labels findings, and posts a review only when asked |
| ci-repair | 9 | Finds the failing job and its cause, fixes it with a regression test, pushes to the failing branch (or opens a pull request when that is the default branch), and never reruns a failed job to make it green |
| ship | 11 | Publishes exactly what was authorized, stops on a failing check or exposed secret, and writes pull requests for their reader |
| unattended | 6 | Runs alone to a ready pull request or a checkpoint that says why there is none, in the mode the owner chose |
| deploy-verify | 6 | Checks that the running service runs the named release and the changed feature works, with a fixed verdict line, and changes nothing |
| consult | 6 | Gets a read-only second opinion from the named model with a neutral brief, and checks it against the code |
| shift-left | 6 | Turns a correction that will recur into the cheapest lasting fix in the right place, after the user agrees |
| skill-eval | 6 | Asks for intent first, names the checks, and runs nothing live without a spending limit |
| cpo | 5 | Holds evidence-based product positions, challenges wrong opinions, and sends nothing on its own |
| cto | 4 | Holds technical positions read from the code, and finds planted design flaws by file and function |
| ui-design | 4 | Asks which design path to take for new work, then builds with the chosen font, colour and spacing |
| browser-qa | 3 | Exercises user journeys in a browser and reports what was covered and what failed |
| decision-review | 3 | Gives a verdict word with its evidence, or explores without a verdict |
| grill-me | 3 | Reads the code, then asks numbered questions with recommendations, and writes nothing |
| handoff | 3 | Writes or restores a handoff tied to the exact commit, without secrets |
| project-catchup | 3 | Briefs a returning user accurately, naming only files and functions that exist |
| agents-md-modernizer | 2 | Shortens an instruction file without losing real rules or inventing commands |
| docs-update | 2 | Updates docs to match current behaviour, with working examples |
| to-spec | 2 | Writes a spec of exactly what was decided, and no file until the user agrees |
| security-audit | 2 | Answers a bounded defensive question without repeating private values |
| design-review | 1 | Reviews a page for planted problems and changes no file |
| learn-by-building | 1 | Leaves the learner's design decision and code in their hands |
| note-creation | 1 | Explains a worked example from the supplied lecture only |
| quiz | 1 | Asks one grounded question and withholds the answer |
| triggers | 48 | Starts the right skill from an ordinary request, and none for ordinary work |

## What the evaluations cannot tell you

- **Offline runs prove nothing about models.** They test the graders.
- **Checks are heuristics.** A grader reads planted evidence and fixed forms. It
  can miss a correct answer worded in an unexpected way, or pass a wrong one.
  Read a passing and a failing transcript before trusting a new check.
- **A missing case is a missing test.** A rule no case exercises can be deleted
  without any result changing. Many suites have three cases or fewer.
- **Results hold for the models and settings that ran.** Another model, client,
  effort level or version can behave differently.
- **Stand-ins are not the real thing.** Pushes go to a local fake origin, and
  `gh`, `codex`, `curl` and the deployed service are stand-ins that answer from
  fixtures. Nothing real is published, deployed or torn down.
- **Small samples are noisy.** A gap of one run in three is often chance.
