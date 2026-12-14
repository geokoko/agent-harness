# agent-harness

Personal extensions for Claude Code, Codex, and Antigravity: a short standing
working agreement, specialist skill contracts, optional references, and safe
installation helpers. Each native client supplies the model, tools, permissions,
sessions, compaction, worktrees, and subagents. This repository adds no agent
runtime or routing layer.

## Skill catalog

| Capability | Addition beyond native behavior | Invocation |
|---|---|---|
| [note-creation](shared-skills/note-creation/SKILL.md) | Greek engineering exam-note standards, complete requested coverage, worked examples, and PDF checks | Native discovery or explicit selection |
| [review](shared-skills/review/SKILL.md) | Multiple-choice focus selection when unclear; report-only evidence contract with specialist references and GitHub PR posting guide | Explicit selection (`evidence-review` in Claude; `review` in Codex; auto-discovered in Antigravity) |
| [decision-review](shared-skills/decision-review/SKILL.md) | Open-ended brainstorming, learning/weekend-project exploration, and evidence-based go/no-go decisions | Native discovery or explicit selection |
| [grill-me](shared-skills/grill-me/SKILL.md) | Relentless one-question-at-a-time design interview with recommendations, codebase lookup first, then a written plan and chat summary | Native discovery or explicit selection (Antigravity also ships a built-in `/grill-me` command) |
| [learn-by-building](shared-skills/learn-by-building/SKILL.md) | Guided learning inside an authorized task: user commits to owned decisions first, user code is reviewed not rewritten, notes separate explained from demonstrated understanding | Native discovery or explicit selection |
| [quiz](shared-skills/quiz/SKILL.md) | Teacher-style quizzing: one question per turn with answer withheld, source-anchored grading, re-asked misses, first-attempt score, optional saved record | Native discovery or explicit selection |
| [cpo](shared-skills/cpo/SKILL.md) | Product strategy, discovery, positioning, pricing, and growth deliverables within granted authority | Native discovery or explicit selection |
| [cto](shared-skills/cto/SKILL.md) | Technical direction, architecture, operational readiness, and engineering priorities | Native discovery or explicit selection |
| [ui-design](shared-skills/ui-design/SKILL.md) | Design direction, responsive UI implementation, external design-skill integration, and verified visual polish | Native discovery or explicit selection |
| [docs-update](shared-skills/docs-update/SKILL.md) | Create or update documentation, release notes, and migration guidance grounded in actual behavior | Native discovery or explicit selection |
| [browser-qa](shared-skills/browser-qa/SKILL.md) | Execute real-browser user journeys through the client's browser integration; reproduce failures and create tests or fixes when requested | Native discovery or explicit selection |
| [skill-eval](shared-skills/skill-eval/SKILL.md) | Compare skill behavior, discovery, and artifacts with reproducible evidence | Native discovery or explicit selection |
| [ci-repair](shared-skills/ci-repair/SKILL.md) | Diagnose a specific failed CI revision and repair its cause with truthful validation | Native discovery or explicit selection |
| [consult](shared-skills/consult/SKILL.md) | Read-only opinion from a different model in fresh context, reconciled and verified before acting | Native discovery or explicit selection |
| [project-catchup](shared-skills/project-catchup/SKILL.md) | Read-only return briefing: recover roadmap and WIP, explain relevant collaborator changes since a baseline, and orient to named areas | Native discovery or explicit selection |
| [agents-md-modernizer](shared-skills/agents-md-modernizer/SKILL.md) | Reduce `AGENTS.md`/`CLAUDE.md`/`GEMINI.md` to non-inferable project constraints, with verified commands/paths and a disposition report | Native discovery or explicit selection |
| [security-audit](shared-skills/security-audit/SKILL.md) | [Cloudflare's skill](THIRD_PARTY_NOTICES.md#cloudflaresecurity-audit-skill) defaults to guidance, supports read-only security review of a single change, and reserves full audits for explicit requests. | Native discovery or explicit selection |
| [handoff](shared-skills/handoff/SKILL.md) | Provider-neutral export with revision identity and stale-evidence reconciliation | Explicit selection (auto-discovered in Antigravity) |
| [ship](shared-skills/ship/SKILL.md) | Scoped publication contract, actual validation, and precise status | Explicit selection (auto-discovered in Antigravity) |
| [deploy-verify](shared-skills/deploy-verify/SKILL.md) | Read-only verification of an existing deployment, exact revision, and bounded baseline comparison | Explicit selection (auto-discovered in Antigravity) |

Ordinary coding, debugging, planning, or review requests proceed with native
client behavior—no skill chain precedes implementation.

- **Explicit invocation names:** Claude Code uses `/evidence-review` (avoiding
  its bundled `/review` alias), `/handoff`, `/ship`, `/deploy-verify`, and
  `/<name>` for all other skills. Codex uses `$<name>` (including `$review`).
  Antigravity reads `~/.agents/skills/` automatically and invokes skills as
  `/<name>` (note that Antigravity ignores Codex's `agents/openai.yaml`, so the
  four opt-in contracts remain auto-discoverable there).
- **Personal working agreements** in [shared/AGENTS.md](shared/AGENTS.md) cover
  scope, shipping authority, dependency disclosure, lean ownership-first code
  changes and caller checks, workspace cleanup, validation, and status
  reporting. The three clients link to them from `claude/CLAUDE.md`,
  `codex/AGENTS.md`, and `antigravity/GEMINI.md`.

## What earns a skill

A skill belongs here when it carries a recurring personal standard, non-obvious
domain knowledge, a precise authorization/output contract, or useful bundled
resources. Keep its description narrow and its root body short; load references
only when the task needs them.

Generic advice to plan, navigate a repository, debug, test, or act like a senior
engineer does not earn a skill. A recurring shortcut earns one when it reliably
delivers a concrete artifact (`docs-update`, `ui-design`, `grill-me`).

## Permissions and state

Each client's sandbox, tool approvals, and service credentials enforce access.
Skill prose states intent; installing skills changes no permissions. The
[provider examples](docs/providers.md) are **unapplied** references—review and
merge only what fits your host.

Native session continuation is the default. Use `handoff` only for an explicit
export or cross-client transfer; there is no harness state directory, journal,
or memory service.

## Install and validate

Both installers require Bash and GNU coreutils (`ln -T`, `realpath -m`). Stock
macOS/BSD utilities do not satisfy this requirement. Run from your stable
checkout:

```bash
scripts/install-codex --dry-run
claude-skills/install.sh --dry-run
```

Both installers default to dry-run and abort before writing if any destination
conflicts. Pass `--apply` after reviewing every planned link:

- **Codex & Antigravity skills:** `scripts/install-codex --apply` links skills
  into `~/.agents/skills/`, which both Codex and Antigravity discover
  automatically.
- **Claude Code skills:** `claude-skills/install.sh --apply` links skills into
  `~/.claude/skills/`.
- **Personal working agreements (optional):** pass `--global-agents` to
  `scripts/install-codex` for Codex (`~/.codex/AGENTS.md`), and manually review
  and link/merge [claude/CLAUDE.md](claude/CLAUDE.md) for Claude Code and
  [antigravity/GEMINI.md](antigravity/GEMINI.md) for Antigravity.

See [installation and updates](docs/install.md) for destination
overrides and cleaning up an older setup.

```bash
scripts/test-helpers
scripts/evaluate-harness --help
scripts/evaluate-survey plan --scope unattended
git diff --check
```

Local tests verify source, metadata, symlink and installation contracts, and
calibrate the behavioral graders using simulated answers. The
[survey guide](evals/README.md) covers editable prompts, automatic and
explicit skill use, unattended reliability, cost per success, and optional
Inspect AI runs. Planning and offline calibration make no model calls.

## Further reading

- [Architecture](HARNESS_ARCHITECTURE.md)
- [Native client configuration and unapplied permission examples](docs/providers.md)
- [Installation and updates](docs/install.md)
- [External skills and how to install them](docs/external-skills.md)
- [Optional planning templates](docs/templates.md)
- [Third-party attribution](THIRD_PARTY_NOTICES.md)
