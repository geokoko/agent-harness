# Claude Code skills

This registry exposes every contract in [the catalog](../README.md#skill-catalog).

- **User-invoked opt-in contracts (17):** `evidence-review`, `handoff`, `ship-checked`,
  `deploy-verify`, `cpo`, `cto`, `note-creation`, `project-catchup`,
  `agents-md-modernizer`, `skill-eval`, `to-spec`, `unattended`, `quiz`,
  `learn-by-building`, `shift-left`, `design-review`, and `security-audit` use thin adapter entrypoints with
  `disable-model-invocation: true`. Invoke them explicitly with `/<name>`. Each
  adapter links `contract.md` and any `references/` directory to the shared
  source without duplicating content.
  `/evidence-review` and `/ship-checked` avoid Claude Code's bundled `/review`
  and `/ship` commands. The `security-audit` adapter links the Codex entry as
  `contract.md` and Cloudflare's unchanged copy as `.upstream/`.
- **Native discovery (7):** every other skill links directly to `shared-skills/`
  and supports both automatic discovery and explicit `/<name>` invocation.

```bash
claude-skills/install.sh --dry-run
claude-skills/install.sh --apply
```

Requires Bash and GNU coreutils (`ln -T`, `realpath -m`), including GNU tools on
macOS. Run from your stable checkout after reviewing the dry-run. Conflicting
files or links abort installation before any links are created.

Optional personal working agreements live in
[claude/CLAUDE.md](../claude/CLAUDE.md); review and merge or link them into
`~/.claude/CLAUDE.md` manually. See
[installation and updates](../docs/install.md) and
[native client configuration](../docs/providers.md). Start a fresh session after
changing installed skills.
