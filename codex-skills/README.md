# Codex (and Antigravity) skills

Relative directory links resolve to canonical sources in
[shared-skills/](../shared-skills/); see [the catalog](../README.md#skill-catalog).
`security-audit` is a directory instead: its entry holds the owner's rules and
links Cloudflare's unchanged copy as `.upstream/`.

- **User-invoked opt-in contracts (17):** `review`, `handoff`, `ship`,
  `deploy-verify`, `cpo`, `cto`, `note-creation`, `project-catchup`,
  `agents-md-modernizer`, `skill-eval`, `to-spec`, `unattended`, `quiz`,
  `learn-by-building`, `shift-left`, `design-review`, and `security-audit` carry
  `agents/openai.yaml` with `allow_implicit_invocation: false`. In Codex, invoke
  them explicitly with `$<name>`.
- **Native discovery (7):** every other skill in `shared-skills/` is
  discoverable from its description and can also be invoked explicitly with
  `$<name>`.
- **Antigravity sharing:** Antigravity (`agy`) automatically discovers skills in
  `~/.agents/skills/` as `/<name>`. Because Antigravity ignores
  `agents/openai.yaml`, user-invoked contracts remain auto-discoverable in
  Antigravity.

Shared skill frontmatter contains only `name` and `description`. Bodies and
references load on demand; invocation policy never authorizes external actions.

```bash
scripts/install-codex --dry-run
scripts/install-codex --apply
```

Requires Bash and GNU coreutils (`ln -T`, `realpath -m`); stock macOS/BSD
utilities are insufficient. Pass `--global-agents` to also link
[codex/AGENTS.md](../codex/AGENTS.md) into `${CODEX_HOME:-$HOME/.codex}`.
Existing files and foreign links are never replaced. See
[installation and updates](../docs/install.md) and
[native client configuration](../docs/providers.md).
