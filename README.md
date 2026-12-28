# agent-harness

Personal extensions for Claude Code, Codex, and Antigravity: a short standing
working agreement, specialist skill contracts, optional references, and safe
installation helpers. Each native client supplies the model, tools, permissions,
sessions, compaction, worktrees, and subagents. This repository adds no agent
runtime or routing layer.

## Skill catalog

| Capability | Addition beyond native behavior | Invocation |
|---|---|---|
| [note-creation](shared-skills/note-creation/SKILL.md) | Greek engineering exam-note standards, complete requested coverage, worked examples, and PDF checks | Explicit selection (auto-discovered in Antigravity) |
| [review](shared-skills/review/SKILL.md) | Multiple-choice focus selection when unclear; report-only evidence contract, optional two-axis branch/PR mode, specialist references, and GitHub PR posting guide | Explicit selection (`evidence-review` in Claude; `review` in Codex; auto-discovered in Antigravity) |
| [decision-review](shared-skills/decision-review/SKILL.md) | Open-ended brainstorming, learning/weekend-project exploration, and evidence-based decisions whose first line is `proceed`, `test`, `defer` or `stop` | Native discovery or explicit selection |
| [grill-me](shared-skills/grill-me/SKILL.md) | Design interview in rounds of numbered questions, each with a `Recommended:` answer that "yes" accepts, after looking up repo facts itself; writes nothing and points to `to-spec` for a written spec | Native discovery or explicit selection (Antigravity also ships a built-in `/grill-me` command) |
| [to-spec](shared-skills/to-spec/SKILL.md) | Synthesize an existing conversation and codebase state into an implementation-ready spec under six fixed headings, writing nothing until the testing seams are agreed | Explicit selection (auto-discovered in Antigravity) |
| [unattended](shared-skills/unattended/SKILL.md) | Runs a spec to a pull request while the user is away, or maintains the project with no spec (`maintain` and `improvise` modes; it asks which mode when the call names none): test exit status as the gate, two fresh reviewers, cross-model `consult`, found defects fixed (unrelated ones on their own draft PR), or a checkpoint saying why there is no PR | Explicit selection (auto-discovered in Antigravity) |
| [learn-by-building](shared-skills/learn-by-building/SKILL.md) | Guided learning inside an authorized task: user commits to owned decisions first, user code is reviewed not rewritten, notes separate explained from demonstrated understanding | Explicit selection (auto-discovered in Antigravity) |
| [quiz](shared-skills/quiz/SKILL.md) | Teacher-style quizzing: one question per turn with answer withheld, source-anchored grading, re-asked misses, first-attempt score, optional saved record | Explicit selection (auto-discovered in Antigravity) |
| [cpo](shared-skills/cpo/SKILL.md) | The project's CPO, who challenges your product opinions; `cpo review`; finished marketing work | Explicit selection (auto-discovered in Antigravity) |
| [cto](shared-skills/cto/SKILL.md) | The project's CTO, who challenges your technical opinions; `cto review` of code, architecture and system design | Explicit selection (auto-discovered in Antigravity) |
| [ui-design](shared-skills/ui-design/SKILL.md) | Builds or refines web interfaces; for a new direction, first asks which design path to take: an outside design skill, the user's description in chat or `design.md`, or built together step by step. Generic principles underneath | Native discovery or explicit selection |
| [design-review](shared-skills/design-review/SKILL.md) | Reviews a web interface against the same principles and reports each problem by element or selector; changes nothing | Explicit selection (auto-discovered in Antigravity) |
| [docs-update](shared-skills/docs-update/SKILL.md) | Rules for documentation work: change only the file named, keep upgrade and migration notes out of the README, keep pending changes unreleased, and release or run nothing on the strength of a docs request | Native discovery or explicit selection |
| [browser-qa](shared-skills/browser-qa/SKILL.md) | Execute real-browser user journeys through the client's browser integration; reproduce failures and create tests or fixes when requested | Native discovery or explicit selection |
| [skill-eval](shared-skills/skill-eval/SKILL.md) | Tells whether one skill earns its place: owner's intent first, three columns (plain, plain plus one sentence, skill) with cost, trusted checks only, fixed first-line verdict | Explicit selection (auto-discovered in Antigravity) |
| [ci-repair](shared-skills/ci-repair/SKILL.md) | Diagnose a failed CI revision, repair its cause with a regression test, push the fix and report the real hosted result | Native discovery or explicit selection |
| [consult](shared-skills/consult/SKILL.md) | Read-only second opinion on code or a design decision from a different model, with an accurate neutral brief, verified before acting | Native discovery or explicit selection |
| [project-catchup](shared-skills/project-catchup/SKILL.md) | Read-only reminder of how a project works, on one screen: purpose, main parts, one flow end to end, what looks unfinished, where to read next; what changed since a date or commit when asked | Explicit selection (auto-discovered in Antigravity) |
| [agents-md-modernizer](shared-skills/agents-md-modernizer/SKILL.md) | Reduce `AGENTS.md`/`CLAUDE.md`/`GEMINI.md` to non-inferable project constraints, with verified commands/paths and a disposition report | Explicit selection (auto-discovered in Antigravity) |
| [security-audit](codex-skills/security-audit/SKILL.md) | [Cloudflare's skill](THIRD_PARTY_NOTICES.md#cloudflaresecurity-audit-skill), unchanged, for a security review of one change or a full audit; the entry adds a spending limit for a full audit, same-vendor subagents, and the owner's evidence and authority rules | Explicit selection (auto-discovered in Antigravity) |
| [handoff](shared-skills/handoff/SKILL.md) | Provider-neutral `HANDOFF.md` for another agent session: timestamped first line, staleness caveat, fixed headings, revision identity, and suggested next skills | Explicit selection (auto-discovered in Antigravity) |
| [ship](shared-skills/ship/SKILL.md) | Scoped publication contract with actual validation, a pull request description written for whoever reads it, and precise status | Explicit selection (auto-discovered in Antigravity) |
| [shift-left](shared-skills/shift-left/SKILL.md) | Turns a correction that will come up again into one approved change: a check or the instruction file in the project, or a line in the global harness skill or agreements, with `Scope:` and `Place:` lines | Explicit selection (auto-discovered in Antigravity) |
| [deploy-verify](shared-skills/deploy-verify/SKILL.md) | Read-only verification of an existing deployment, exact revision, and bounded baseline comparison | Explicit selection (auto-discovered in Antigravity) |

Ordinary coding, debugging, planning, or review requests proceed with native
client behavior—no skill chain precedes implementation.

- **Explicit invocation names:** Claude Code uses `/evidence-review` and
  `/ship-checked` (avoiding its bundled `/review` and `/ship` commands) and
  `/<name>` for all other skills; the seventeen user-invoked skills
  (`evidence-review`, `handoff`, `ship-checked`, `deploy-verify`,
  `cpo`, `cto`, `note-creation`, `project-catchup`, `agents-md-modernizer`,
  `skill-eval`, `to-spec`, `unattended`, `quiz`, `learn-by-building`,
  `shift-left`, `design-review`, `security-audit`) carry
  `disable-model-invocation: true` so they pay zero startup context load. Codex
  uses `$<name>` (including `$review`) and enforces the same seventeen opt-in
  policies via
  `agents/openai.yaml`. Antigravity reads `~/.agents/skills/` automatically and
  invokes skills as `/<name>` (Antigravity ignores Codex's `agents/openai.yaml`,
  so all catalog entries remain auto-discoverable there).
- **Personal working agreements** in [shared/AGENTS.md](shared/AGENTS.md) cover
  scope, shipping authority, dependency disclosure, lean ownership-first code
  changes and caller checks, workspace cleanup, validation, and status
  reporting. The three clients link to them from `claude/CLAUDE.md`,
  `codex/AGENTS.md`, and `antigravity/GEMINI.md`.

## What earns a skill

A skill belongs here when it addresses an observed failure mode or carries a
recurring personal standard, non-obvious domain knowledge, a precise
authorization/output contract, or useful bundled resources. Keep it
**user-invoked** (zero startup context load in Claude Code and Codex) unless
the model needs to reach it autonomously or another skill must invoke it; for
model-invoked skills, keep descriptions sharp and load references only on
demand.

Generic advice to plan, navigate a repository, debug, test, or act like a senior
engineer does not earn a skill. Prune rules that no longer change model
behavior over defaults. A recurring shortcut earns one when it reliably
delivers a concrete artifact (`docs-update`, `ui-design`, `grill-me`,
`to-spec`).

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
calibrate the behavioral graders using simulated answers.
[How the evaluations work](evals/how-it-works.md) explains what they test and
how one trial runs. The [survey guide](evals/README.md) covers editable prompts, automatic and
explicit skill use, unattended reliability, cost per success, and optional
Inspect AI runs. Planning and offline calibration make no model calls.

## Further reading

- [Architecture](HARNESS_ARCHITECTURE.md)
- [Native client configuration and unapplied permission examples](docs/providers.md)
- [Installation and updates](docs/install.md)
- [External skills and how to install them](docs/external-skills.md)
- [Optional planning templates](docs/templates.md)
- [Third-party attribution](THIRD_PARTY_NOTICES.md)
