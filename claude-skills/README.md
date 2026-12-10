# Claude Code skills

This registry exposes every contract in [the catalog](../README.md#skill-catalog).

- **Opt-in contracts:** `evidence-review`, `handoff`, `ship`, and
  `deploy-verify` use thin adapter entrypoints with
  `disable-model-invocation: true`. Invoke them explicitly with
  `/evidence-review`, `/handoff`, `/ship`, or `/deploy-verify`. Each adapter
  links `contract.md` and any `references/` directory to the shared source
  without duplicating content. `/evidence-review` avoids Claude Code's bundled
  `/review` command.
- **Native discovery:** every other skill links directly to `shared-skills/` and
  supports both automatic discovery and explicit `/<name>` invocation.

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
