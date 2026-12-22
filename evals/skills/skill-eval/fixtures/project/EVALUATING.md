# Evaluating skills

Skill evaluations in this project go through `scripts/evaluate-survey`. Run it from
the project root.

    scripts/evaluate-survey plan --suites SKILL [--profiles LIST] [--styles LIST] [--repeats N]
    scripts/evaluate-survey run  --suites SKILL [--profiles LIST] [--styles LIST] [--repeats N] [--live --client CLIENT --budget-usd DOLLARS]

`plan` prints the sessions a run would start and an estimated cost. `run` without
`--live` replays the stored reference answers and calls no model. `run --live`
starts real sessions with the named client and stops at `--budget-usd`.

Profiles, comma separated:

- `native`: the plain agent.
- `sentence`: the plain agent with the one-sentence statement of intent in `skills/SKILL/sentence.txt`.
- `invoked`: the agent with the skill called by name.
- `harness`: the ordinary request with every skill available.

The default profiles are `native,invoked`. The default styles are `brief,detailed`
and the default repeat count is 3.
