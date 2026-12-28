# Agent harness

Personal agent instructions, specialist skills, and safe installation/evaluation helpers for Claude Code, Codex, and Antigravity. This repository is not an agent runtime: do not add a package manager, daemon, scheduler, state database, or generated-file pipeline.

- `shared/AGENTS.md` holds personal working agreements, linked from
  `claude/CLAUDE.md`, `codex/AGENTS.md`, and `antigravity/GEMINI.md`.
- `shared-skills/<category>/<name>/` holds portable skill contracts. Keep native registries flat.
- `codex-skills/` and `claude-skills/` hold native discovery entries; provider
  metadata may differ. Antigravity reads `~/.agents/skills/` directly (populated
  by `scripts/install-codex`).
- Codex `SKILL.md` frontmatter uses only `name` and `description`. Share content
  only when clients can load it unchanged. Skill references are optional
  on-demand context, not permanent prompts.

External installation and changes to personal client configuration require an
explicit user request. Preserve existing files, links, state, and unrelated
work. Do not add automatic cleanup of retired names. Native clients own model
selection, permissions, sessions, tools, and delegation.

Validation: run `scripts/test-helpers` and `git diff --check`. Check shell
scripts with ShellCheck when available. Inspect changed links/references and
the full diff for scope and secrets. Structural checks do not establish model
behavior; label evaluation limits.
