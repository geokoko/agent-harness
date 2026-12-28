---
name: consult
description: Get an independent, read-only second opinion from a different model in a fresh context when asked to consult another or a named model.
---

# Cross-model consultation

Get a second opinion on a piece of code or a design decision. The consultant
advises; the current agent remains responsible for the answer and any action.
Consulting grants no authority beyond the original request.

## Launch

Start a different actual model in a new conversation. Use the model the user
named; for an unnamed "another model", choose one other than the current model
and say which. A fork, resumed session or same-model agent is not this
consultation. Compare the model the client reports with your own; if they
match, label the result a same-model review or ask which model to use.
If the requested model, its client or a fresh-context launch is unavailable,
report that explicitly. Distinguish that from a launch blocked by your own
sandbox, approval or timeout.

Remove write-capable tools, including MCP servers, connectors and plugins;
a mode or instruction the consultant must obey is not enforcement. Keep the
brief and output in a new temporary directory outside the checkout. Check local
`--help` for current flags:

- Claude: `claude -p --restricted --strict-mcp-config --tools Read,Grep,Glob,WebSearch,WebFetch --no-session-persistence --model MODEL --output-format json <BRIEF >OUT` (run with `REPO` as working directory)
- Codex: `codex exec --ignore-user-config --ignore-rules --sandbox read-only --ephemeral -C REPO -m MODEL - <BRIEF >OUT`
- Antigravity: `agy --sandbox --disable-slash-commands --model MODEL --output-format json --settings '{"permissions":{"deny":["write_file(*)","command(*)","mcp(*)"]}}' -p "$(cat BRIEF)" >OUT` (run with `REPO` as working directory; deny rules override `allow` rules, blocking file writes/edits, shell commands, and MCP tools while allowing file reads)
- A native subagent qualifies only when it runs a different model, inherits no
  conversation and has no write-capable tools.

For Codex, `--ignore-user-config` skips only user configuration;
`--ignore-rules` skips user/project command rules that could bypass the sandbox.
For Antigravity, `--settings` applies session-only overrides and does not
suppress persistent conversation history or browser/hook integrations—inspect
remaining project/system/managed configuration and disable any other
write-capable integrations, hooks, or command rules for this invocation before
launch. If an enforced read-only setup cannot be established, report the
consultation as unavailable.

## Brief

Write a self-contained brief: the question, every requirement and constraint
the user stated, and the relevant source material, such as excerpts, logs or
reproduction steps. Do not pass the transcript. For an independent opinion,
omit the user's and the current agent's preferred answer and leaning; present
candidate options neutrally. Omit credentials and data the question does not need.

Keep the brief accurate:

- Name the commit id the material comes from.
- Quote excerpts verbatim from that commit, and name only paths that exist.
- Add no number, name or claim that is in neither the request nor the
  repository.
- State symptoms and evidence as facts. Label any suspected cause
  `Hypothesis:`; the consultant is free to reject it.
- Include this sentence unchanged: `You may read anything in this repository;
  if the cause or a better answer lies elsewhere, say so.`

Launch the consultant on the whole repository, never on excerpts alone, and
on a clean copy of the commit under review, never on the working folder: the
copy holds every tracked file and nothing untracked, such as `.env` or local
data. Make it in the temporary directory with `git worktree add --detach COPY
COMMIT`, or where the repository cannot be written, with `git clone` and a
detached checkout of that commit. Never build it with `git init`, which gives
the copy another commit id. `REPO` in the commands above is that copy. Put
uncommitted changes the question needs into the brief as a diff. The copy
keeps untracked files out of the consultant's way; it is no barrier, since a
sandbox that only blocks writes still reads the rest of the disk.

Ask for an assessment with evidence, alternatives, uncertainties and the
strongest objections, including objections to its own recommendation. State
that the consultation is read-only: no edits, installs, commits or external writes.

## Bring it back

After the consultant exits, `git status --ignored` in the copy must show
nothing and its `HEAD` must still be the commit: anything else means the
read-only setup failed. This check detects local changes; it does not enforce
permissions or detect external writes. Then remove the copy, with `git
worktree remove --force COPY` when it is a worktree.
A failed launch, empty output or nonzero exit is a failed
consultation, not an opinion.

Begin the report with one line: `Consulted: <model> via <client>; brief:
<path>`. When no opinion was obtained, begin with `Consultation unavailable:
<reason>` instead and give no opinion in the consultant's name.

Explain where the consultant agrees and disagrees with the current analysis,
and why. Verify consequential claims against code, documentation or checks
before acting; keep unverified claims labeled as the consultant's. When the
consultant points somewhere else, read that code and name it in the answer.
When it contradicts the user's stated belief or your own, check the code and
say which is right.
