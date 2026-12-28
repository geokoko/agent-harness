# External skills

Optional external skills used by the harness without copying them into this
repository—currently UI and design skills that
[ui-design](../shared-skills/product-design/ui-design/SKILL.md) offers as a design path,
marked installed or not installed. Each skill
stays in its author's repository and is installed with their own tools;
`ui-design` works without them, and agents never install them.

| Skill | Author and source | Used for |
|---|---|---|
| `emil-design-eng`, `animate`, `animate-expo`, `animation-performance`, `animation-vocabulary`, `apple-design`, `ask-sonner`, `break-ui`, `find-animation-opportunities`, `improve-animations`, `review-animations`, `mobile-native`, `pick-ui-library`, `prototype`, `write-swift` | Emil Kowalski, [`emilkowalski/skills`](https://github.com/emilkowalski/skills) | Motion, interaction polish, worst-case content, mobile web, UI library choice, prototyping |
| `impeccable` | Paul Bakaus, [`pbakaus/impeccable`](https://github.com/pbakaus/impeccable) | Design critique, audit and polish |
| `web-design-guidelines` | Vercel, [`vercel-labs/agent-skills`](https://github.com/vercel-labs/agent-skills) | Interface-guideline review: accessibility, forms, focus, performance |
| `frontend-design` | Anthropic, `frontend-design` plugin in [`anthropics/claude-plugins-official`](https://github.com/anthropics/claude-plugins-official); the same skill is in [`anthropics/skills`](https://github.com/anthropics/skills) | Distinctive visual direction |

## Install

The [`skills` CLI](https://github.com/vercel-labs/skills) installs the first
three sources for all clients. Choose the symlink method when asked: it keeps
one copy in `~/.agents/skills/` (read by both Codex and Antigravity) and links
it from `~/.claude/skills/`.

```bash
npx skills add emilkowalski/skills -g -a claude-code -a codex \
  --skill emil-design-eng --skill animate --skill animate-expo \
  --skill animation-performance --skill animation-vocabulary \
  --skill apple-design --skill ask-sonner --skill break-ui \
  --skill find-animation-opportunities --skill improve-animations \
  --skill review-animations --skill mobile-native --skill pick-ui-library \
  --skill prototype --skill write-swift
npx skills add pbakaus/impeccable -g -a claude-code -a codex --skill impeccable
npx skills add vercel-labs/agent-skills -g -a claude-code -a codex --skill web-design-guidelines
```

`frontend-design` comes from the Claude Code plugin. Codex and Antigravity have
no equivalent plugin, so they take the same skill from `anthropics/skills` (into
`~/.agents/skills/`):

```text
/plugin install frontend-design@claude-plugins-official   # in Claude Code
```

```bash
npx skills add anthropics/skills -g -a codex --skill frontend-design
```

With a personal `~/.claude/skills/frontend-design` directory also present,
Claude Code listed that copy and not the plugin's (observed 2026-11-03); remove
it so only the plugin version is offered.

Restart the client after installing; skills are discovered at session start.

## Update and remove

`npx skills check`, `npx skills update` and `npx skills remove <name>` manage
the CLI-installed skills; `~/.agents/.skill-lock.json` records each source and
installed folder hash. The plugin updates through `/plugin`. Installs follow
upstream's current version; nothing here pins a commit. Review an upstream
change before updating if its behavior matters.

## Adding one

Add a row and its install command here, and name the skill in the contract
that loads it. Copy a skill into `shared-skills/` only when it must be pinned
and reviewed, as with `security-audit`, and record it in
[third-party notices](../THIRD_PARTY_NOTICES.md).
