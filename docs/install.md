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
Ordinary installs are additive. A smaller selection leaves existing links alone.
Run the same command after pulling changes to add new entries. Edits to
already linked skills take effect when the client reloads.

The installer refuses duplicate names, foreign links and obstructed destinations
before writing. Use the full installers below for custom paths or global rules.

## Maintain installed skills

Use one maintenance mode at a time with `scripts/install`. Each command below
is a preview. Read the paths, then repeat the command with `--apply` to write.

| What you want | Preview | Effect |
| --- | --- | --- |
| Add study skills to the current setup | `scripts/install --category learning` | Adds missing entries and leaves all other categories alone. |
| Clean up after old Codex commands were retired | `scripts/install --prune --client codex` | Removes obsolete links only. It adds nothing and leaves current commands in place. |
| Switch Claude Code to a new clone | `scripts/install --migrate --client claude` | Repoints existing selected links to this checkout. Missing and retired commands stay as they were. |
| Keep both clients on the full catalog | `scripts/install --sync --all` | Adds missing commands, migrates existing links and removes retired links. |
| Keep only two categories in Claude Code | `scripts/install --sync --category learning --category reasoning --client claude` | Also removes other managed categories in Claude Code. Codex stays unchanged. |

**A sync uses the entire selection you give it.** Repeat every category you
want to keep. Omitting `--category` selects all categories. Omitting `--client`
selects both clients. Retired entries have no current category, so `--prune`
accepts a client filter and rejects a category filter.

### Recognizing older links

The installer checks for a symlink with the same name as its entry under
`codex-skills/` or `claude-skills/` in this checkout. It can recognize a
retired entry even when the last component is missing. To recognize another
checkout, it uses Git to compare local GitHub `origin` URLs. SSH and HTTPS
forms match. Keep the old checkout available until migration finishes.

Real files, directories and unrelated symlinks are preserved. If the owner
of a link cannot be verified, cleanup skips it. A conflict at a required
destination stops the plan before any changes. Inspect the specific path
with `readlink` if a checkout has already been deleted. A legacy `geo`
link to a whole registry is kept while another retained skill link uses it.
On a write error the installer attempts to undo the link changes from that run.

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

Git updates the checkout. The installer uses only the files on disk and never
fetches or switches branches. When only skill text changes, existing links pick
it up on client reload. To update a full installation after commands change,
run these commands from the stable checkout and review the preview before applying.

```bash
git pull --ff-only
scripts/install --sync --all --dry-run
scripts/install --sync --all --apply
```

For a smaller installation, replace `--all` in both commands with the categories
you want to keep. Check active hooks before retiring old source paths and
verify discovery in a fresh session. The standalone shell installers remain
additive and leave retired names in place.

## Existing task data

Keep legacy checkpoints, reports, baselines, and session notes where they live.
No automatic migration or new state directory is used. When explicitly
requested, `handoff` can read selected legacy artifacts, reconcile them against
live Git state, and export relevant facts while leaving originals untouched.
