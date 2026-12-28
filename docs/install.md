# Install or update the harness

Install from the stable checkout you keep for everyday use—never from a
temporary comparison worktree. See [README.md](../README.md) for the skill
catalog.

## Install by category

Use Python 3.9 or newer. The profile installer uses only the standard library.
Run it from the stable checkout that should own the links.

```bash
scripts/install --list
scripts/install --category learning --category reasoning --dry-run
scripts/install --category learning --category reasoning --apply
scripts/install --all --client claude --dry-run
```

The default selects both clients and previews changes. Use `--client codex`
or `--client claude` to narrow the selection. `--list` includes the command
names for the selected clients. The Codex directory also serves Antigravity.
Selections are additive. A smaller selection leaves existing links alone.
Run the same command after pulling changes to add new entries. Edits to
already linked skills take effect when the client reloads.

The installer refuses duplicate names, foreign links and obstructed destinations
before writing. Use the full installers below for custom paths or global rules.

## New installation

Both installers require Bash and GNU coreutils (`ln -T` and `realpath -m`).
Stock macOS/BSD utilities do not support these flags; put GNU coreutils on
`PATH` first when installing on macOS.

Run as your normal user, without `sudo`:

```bash
scripts/install-codex --dry-run
claude-skills/install.sh --dry-run
```

- **Codex & Antigravity skills:** `scripts/install-codex` defaults to
  `~/.agents/skills/`, which both Codex and Antigravity (`agy`) discover
  automatically. Use `--skills-dir DIRECTORY` to target another path.
- **Claude Code skills:** `claude-skills/install.sh` defaults to
  `~/.claude/skills/`. Use `--skills-dir DIRECTORY` to target another path.

Review every planned link, then rerun with `--apply`. Both installers abort
before creating any links if a conflict exists; they accept existing links that
already point to the intended source and never replace real files, foreign
links, or dangling links.

### Personal working agreements (optional)

All three clients share [shared/AGENTS.md](../shared/AGENTS.md) through client
symlinks:

- **Codex:** pass `--global-agents` (and optionally `--codex-home DIRECTORY`) to
  `scripts/install-codex` to link `codex/AGENTS.md` into
  `${CODEX_HOME:-$HOME/.codex}/AGENTS.md`.
- **Claude Code:** review and manually merge or link
  [claude/CLAUDE.md](../claude/CLAUDE.md) into `~/.claude/CLAUDE.md`.
- **Antigravity:** review and manually merge or link
  [antigravity/GEMINI.md](../antigravity/GEMINI.md) into `~/.gemini/GEMINI.md`
  (or `~/.gemini/config/GEMINI.md`, `~/.gemini/AGENTS.md` or
  `~/.gemini/config/rules/` per your local setup).

### Verify discovery

Start a fresh session in each client and inspect discovered skills:
- Invoke the seventeen user-invoked contracts explicitly in Codex (`$review`,
  `$handoff`, `$ship`, `$deploy-verify`, `$cpo`, `$cto`, `$note-creation`,
  `$project-catchup`, `$agents-md-modernizer`, `$skill-eval`, `$to-spec`,
  `$unattended`, `$quiz`, `$learn-by-building`, `$shift-left`, `$design-review`, `$security-audit`) and Claude Code
  (`/evidence-review`, `/handoff`, `/ship-checked`, `/deploy-verify`, `/cpo`, `/cto`,
  `/note-creation`, `/project-catchup`, `/agents-md-modernizer`, `/skill-eval`,
  `/to-spec`, `/unattended`, `/quiz`, `/learn-by-building`, `/shift-left`, `/design-review`, `/security-audit`).
- In Antigravity, all skills in `~/.agents/skills/` are auto-discoverable and
  invocable as `/<name>` because Antigravity ignores Codex's `agents/openai.yaml`.
  Antigravity also ships a built-in `/grill-me` command.
- Installation never configures hooks, MCP servers, model selection, or
  permissions. [docs/providers.md](providers.md) holds unapplied examples.

## Updating an older installation

1. Inspect existing links and active hooks before removing old source paths.
   End sessions running retired hooks and remove only their reviewed config
   entries.
2. Preview installation from the stable checkout with `--dry-run`. Inspect
   symlink chains (including any legacy `~/.claude/skills/geo` umbrella) with
   `readlink` before changing them; preserve unrelated skills and real
   directories.
3. Remove individually verified obsolete or dangling links with
   `unlink EXACT_PATH`. The installers intentionally do not prune retired names;
   never recursively delete a skills directory to clear conflicts.
4. Apply the reviewed links with `--apply` and verify discovery in a fresh
   session.

## Existing task data

Keep legacy checkpoints, reports, baselines, and session notes where they live.
No automatic migration or new state directory is used. When explicitly
requested, `handoff` can read selected legacy artifacts, reconcile them against
live Git state, and export relevant facts while leaving originals untouched.
