# Harness architecture

The model chooses the strategy. The native client runs tools, enforces execution
permissions, and preserves sessions. This repository supplies specialist skill
contracts, an optional personal working agreement, two safe installers, and
local contract checks—no agent loop, scheduler, model router, database, or MCP
server.

```mermaid
flowchart LR
  U[Objective, scope, authority] --> C[Native client and chosen model]
  I[Personal preferences and project facts] --> C
  C --> S[Selected specialist contract]
  S --> R[Relevant references only]
  C --> P[Native execution permissions]
  P --> T[Shell, filesystem, browser, MCP, APIs]
  T --> E[Tests and observed evidence]
  E --> C
  C <--> H[Native session history and Git artifacts]
  C -. useful independent work .-> A[Native subagents or worktrees]
  C -. explicit export .-> D[Portable handoff]
```

## Context layers

Each layer has its own lifetime:

1. **Personal invariants:** optional [shared/AGENTS.md](shared/AGENTS.md),
   exposed via `claude/CLAUDE.md`, `codex/AGENTS.md`, and
   `antigravity/GEMINI.md`. It defines scope, preservation of unrelated work,
   explicit shipping authority, dependency disclosure, lean ownership-first
   code changes and caller checks, workspace cleanup, validation, and accurate
   status reporting.
2. **Project facts:** the target repository's own instruction files, commands,
   and docs. No global stack assumptions or mandatory repo-wide scans.
3. **Task:** current objective, constraints, authority, and acceptance criteria.
4. **Skill:** native discovery, a compact contract, then only the references
   needed for that task.
5. **Evidence:** targeted reads, executed checks, and artifacts informing the
   next step.

Native clients own history, compaction, retrieval, and caching. Keep invariant
text stable, leave changing evidence in ordinary tool results, and avoid
preloading references or tracking task progress in global rules. Cached content
still occupies context; source bytes are a size proxy, not measured tokens or
billing.

## Skill lifecycle and client differences

Each skill lives under `shared-skills/<category>/<name>/`. The two client
registries stay flat, so a change of category preserves command names.
`scripts/install` discovers categories from the directory tree and matches
client entries through their links. It checks all selected destinations
before writing. Additive installs remain the default. Explicit maintenance
modes use the current catalog and symlink targets to recognize managed
entries without a persistent installation manifest. The full installers
still support their original flags.

[shared-skills/](shared-skills/) holds the canonical body for every skill in
[the catalog](README.md#skill-catalog). Shared frontmatter contains only `name`
and `description`. Cloudflare's `security-audit` skill keeps its upstream
description and files unchanged; each client reaches it through a small entry
(`codex-skills/security-audit/SKILL.md`, which Claude Code's adapter links as
`contract.md`) holding the owner's rules, with the copy linked as `.upstream/`.
The leading dot keeps Codex from listing the copy's own `SKILL.md` as a
second, automatically chosen skill. See the [third-party notices](THIRD_PARTY_NOTICES.md)
for the pinned revision.

Seventeen skills are user-invoked opt-in contracts: `review` (`evidence-review`
in Claude Code), `handoff`, `ship` (`ship-checked` in Claude Code), `deploy-verify`, `cpo`, `cto`,
`note-creation`, `project-catchup`, `agents-md-modernizer`, `skill-eval`,
`to-spec`, `unattended`, `quiz`, `learn-by-building`, `shift-left`, `design-review`, and `security-audit`. The remaining seven
skills in `shared-skills/` use native discovery. Each client enforces discovery with its own native mechanism:

- **Codex (`codex-skills/`):** relative directory symlinks into
  `shared-skills/`. The seventeen opt-in sources include `agents/openai.yaml` with
  `allow_implicit_invocation: false`; invoke them explicitly with `$<name>`.
- **Claude Code (`claude-skills/`):** direct symlinks for the seven
  auto-discoverable skills, and seventeen thin adapter directories with
  `disable-model-invocation: true` linking `contract.md` and `references/` (when
  present) to the shared source. The review and ship adapters are named
  `/evidence-review` and `/ship-checked` to avoid colliding with Claude's bundled
  `/review` and `/ship` commands.
- **Antigravity (`agy`):** automatically discovers `~/.agents/skills/` (the same
  directory populated by `scripts/install-codex`), invoking skills as `/<name>`.
  Because Antigravity ignores Codex's `agents/openai.yaml`, user-invoked
  contracts remain auto-discoverable in Antigravity alongside the rest of the
  catalog. Antigravity also ships its own built-in `/grill-me` slash command.

Invocation controls govern discovery, not execution authority. Specialist
references (`review/references/*`, `cpo/references/*`,
`browser-qa/references/performance.md`, `design-review/references/principles.md`,
`deploy-verify/references/monitor.md`, `note-creation/references/note-template.md`,
`quiz/references/*`, `ui-design/references/*`,
`project-catchup/references/return-briefing.md`,
`agents-md-modernizer/references/loaders.md`) load on demand only when the
specific request calls for them. Optional planning formats live in
[docs/templates.md](docs/templates.md).

## Model choice, tools, and delegation

Model and effort selection belong to the active client session—no model mapping
table, stage ladder, or task classifier lives here. Use the tools actually
exposed in that session; API feature announcements do not establish that a local
client provides a tool.

Native subagents are useful for independent exploration, isolated review, or
separable implementation, with no required panel or fixed phase schedule.
Concurrent edits use separate worktrees when helpful; worktrees share Git
metadata and may share ports, services, and credentials. A requested
[consult](shared-skills/reasoning/consult/SKILL.md) runs a different model in a fresh,
enforced read-only context via CLI or a qualifying different-model subagent.

The shell scripts (`scripts/install-codex`, `claude-skills/install.sh`,
`scripts/test-helpers`) only create verified links and run local checks.
Installation conflicts exit nonzero before creating any links and never modify
existing files.

## State, memory, and recovery

Native session continuation is the default. Durable facts live in Git, source
files, tests, and requested artifacts—not in a custom journal or state store.

When explicitly requested, [handoff](shared-skills/reasoning/handoff/SKILL.md) exports a
concise, revision-linked snapshot to the requested/existing path (otherwise
`HANDOFF.md` or a collision-safe task filename). A receiving session reconciles
the snapshot against live Git state: saved checks apply only to their recorded
revision, and saved authority is historical context, not fresh permission.

## Permissions

User authorization and host execution permissions are separate. Authorized local
work proceeds without invented approval gates; external publication, production
actions, and messages require both explicit user authority and host permission.
Skills cannot grant or revoke host access.

[docs/providers.md](docs/providers.md) provides **unapplied** permission and
sandbox examples for Codex, Claude Code, and Antigravity. Workspace write access
still allows destructive edits inside the workspace, command-prefix rules do not
cover every equivalent script or API call, and hook enforcement varies by client
(e.g., Codex lacks blocking `PreToolUse` `ask`; Antigravity user/workspace
`hooks.json` hooks fail open on error). Verify effective host settings before
relying on a restriction.

## Validation and observability

[scripts/test-helpers](scripts/test-helpers) validates shell syntax (plus
ShellCheck when installed) and runs deterministic unit tests over isolated
temporary destinations covering installer conflict guards, symlink paths,
metadata, opt-in policies, and installed Markdown references. Structural checks
do not prove model competence.

Native client transcripts and usage counters provide model-run observability.
Record measured values and missing data separately; keep the smallest mechanism
supported by evidence, and retire any skill whose behavior becomes native after
model or client upgrades.
