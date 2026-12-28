# Native client configuration

Claude Code, Codex, and Antigravity supply the agent loop, model selection,
tools, sessions, compaction, worktrees, and execution permissions. This
repository supplies portable contracts and native discovery metadata—no provider
mapping file or API adapter is needed. Keep the active session model unless the
task gives a concrete reason to change it.

## Discovery and tools

- **Codex (`codex-skills/`):** links every canonical source into
  `~/.agents/skills/`. The seventeen user-invoked contracts (`review`,
  `handoff`, `ship`, `deploy-verify`, `cpo`, `cto`, `note-creation`,
  `project-catchup`, `agents-md-modernizer`, `skill-eval`, `to-spec`,
  `unattended`, `quiz`, `learn-by-building`, `shift-left`, `design-review`, `security-audit`) carry `agents/openai.yaml` with
  `allow_implicit_invocation: false`; invoke them explicitly with `$<name>`.
  The other seven skills in
  [the catalog](../README.md#skill-catalog) use native discovery.
  [Codex skills](https://learn.chatgpt.com/docs/build-skills).
- **Claude Code (`claude-skills/`):** links the seven auto-discoverable skills
  directly into `~/.claude/skills/`, and wraps the seventeen user-invoked
  contracts in thin adapters with `disable-model-invocation: true`
  (`/evidence-review` and `/ship-checked` avoid Claude's bundled `/review` and
  `/ship` commands).
  [Claude skills](https://code.claude.com/docs/en/skills).
- **Antigravity (`agy`):** automatically discovers `~/.agents/skills/` (the
  directory populated by `scripts/install-codex`), exposing skills as `/<name>`
  under a shared 20,000-token customization budget alongside custom subagents,
  workflows, and MCP tools. Because Antigravity ignores `agents/openai.yaml`,
  user-invoked contracts remain auto-discoverable in Antigravity unless
  explicitly overridden. Antigravity also ships a built-in `/grill-me` slash
  command and loads project rules cumulatively from `AGENTS.md`, `GEMINI.md`,
  and `.agents/rules/*.md` (24,000-byte per-file cap; 20,000-token aggregate
  rules budget). Global personal rules live under `~/.gemini/` (see
  [antigravity/GEMINI.md](../antigravity/GEMINI.md) and
  [installation](install.md)).
  [Antigravity skills](https://antigravity.google/docs/skills),
  [Antigravity rules](https://antigravity.google/docs/rules).

Use the tools actually exposed by the session according to their contracts. API
support for programmatic calling, tool search, or computer use does not
establish that a local client exposes it, and linking a skill neither installs
integrations nor grants access.

For `browser-qa`:
- **GPT/Codex:** use the [GPT/Codex browser extension](https://learn.chatgpt.com/docs/chrome-extension).
- **Claude Code:** use [Claude in Chrome](https://code.claude.com/docs/en/chrome).
- **Antigravity:** use Antigravity's built-in browser capability when available
  (or a configured Chrome MCP if preferred); see
  [Antigravity browser](https://antigravity.google/docs/ide/browser).

If the active client's browser integration is unavailable, report the blocker
instead of installing a separate browser driver or silently substituting another
stack.

## Permission examples — UNAPPLIED

Codex and Claude Code examples were checked against official docs on
**2026-09-29**; Antigravity examples were checked against `agy 1.5.28` and
official docs on **2026-12-10**. None of these examples are installed or applied
by this repository—review and merge deliberately with your local and managed
settings.

### Codex: workspace edits, restricted reads, and reviewed escalation

Example `config.toml` for a client supporting permission profiles:

```toml
approval_policy = "on-request"
approvals_reviewer = "user"
default_permissions = "harness-workspace"

[permissions.harness-workspace]
extends = ":workspace"

[permissions.harness-workspace.filesystem]
":root" = "deny"
":minimal" = "read"

[permissions.harness-workspace.network]
enabled = false
```

This profile permits workspace and temporary-file writes while protecting
metadata paths and restricting other reads to the runtime baseline. Grant read
access to exact installed-skill source paths if needed. Permission profiles are
beta and do not compose with legacy `sandbox_mode` settings; remove conflicts
before relying on a profile. [Codex profiles](https://learn.chatgpt.com/docs/permissions),
[Approval configuration](https://learn.chatgpt.com/docs/agent-approvals-security).

For an additional command-specific prompt, a native `rules/*.rules` example is:

```python
prefix_rule(
    pattern = ["git", "push"],
    decision = "prompt",
    justification = "Review publication before executing it.",
    match = ["git push origin HEAD"],
)
```

Validate with
`codex execpolicy check --rules PATH_TO_RULES -- git push origin HEAD`. Prefix
rules match command invocations, not every equivalent script or API call.
[Codex rules](https://learn.chatgpt.com/docs/agent-configuration/rules).

### Claude Code: local edits with tool approvals and sandboxed commands

Example project `.claude/settings.json`:

```json
{
  "permissions": {
    "defaultMode": "acceptEdits",
    "blockReadsOutsideWorkingDirectories": true,
    "ask": ["Bash(git push *)", "Bash(gh *)", "mcp__*"]
  },
  "sandbox": {
    "enabled": true,
    "failIfUnavailable": true,
    "allowUnsandboxedCommands": false,
    "network": {"allowedDomains": []}
  }
}
```

This example permits local edits, adds a file-read fence, and prompts on listed
commands/tools. Replace `mcp__*` with exact tool rules after inspecting
installed schemas. Empty `allowedDomains` preapproves no hosts itself, though
other settings can expand access; Bash sandboxes can still expose readable local
files or environment variables. Inspect `/permissions` and `/sandbox` before
relying on the boundary.
[Claude permissions](https://code.claude.com/docs/en/permissions),
[Claude sandbox](https://code.claude.com/docs/en/sandboxing).

### Antigravity (`agy`): sandboxed modes and `action(target)` rules

In an interactive `agy` CLI session, press `Shift+Tab` to cycle execution modes
(`default` → `accept-edits` → `auto` → `plan`), or launch with `--mode auto --sandbox`
(auto mode requires the OS terminal sandbox and may be restricted on managed
org accounts). Manage rules interactively via `/permissions` or `/config`.

Example `~/.gemini/antigravity-cli/settings.json` permission rules (unapplied):

```json
{
  "permissions": {
    "deny": ["command(git push --force)", "command(rm -rf /)"],
    "ask": ["command(git push)", "command(gh)", "mcp(*)"]
  }
}
```

Antigravity evaluates `action(target)` rules strictly in **`Deny` > `Ask` > `Allow`**
order (supported actions include `write_file(...)`, `command(...)`, and
`mcp(...)`—bare tool names without parentheses are ignored, as verified against
`agy 1.5.28`). Session-only overrides can be passed via `agy --settings '{...}'`.
[Antigravity permissions](https://antigravity.google/docs/permissions),
[Antigravity sandbox](https://antigravity.google/docs/sandbox),
[Antigravity CLI reference](https://antigravity.google/docs/cli/reference).

### Unattended launch profiles (unapplied)

Keep interactive sessions lightweight and activate persistence, higher effort,
and unattended PR/checkpoint contracts only on deliberate away-from-keyboard
runs (pairing native client modes with the user-invoked
[unattended](../shared-skills/software-engineering/unattended/SKILL.md) skill):

- **Antigravity (`agy`):** `agy --mode auto --sandbox` (and `/goal` +
  `/unattended` inside the session; requires unprivileged user namespaces on
  Linux via an AppArmor profile for `agy`).
- **Codex:** `codex --sandbox workspace-write -c model_reasoning_effort='"high"'`
  with `$unattended` in the launch prompt.
- **Claude Code:** `claude --permission-mode acceptEdits --effort high` with
  `/unattended` in the launch prompt and `sandbox.enabled: true`. When
  `attribution.commit` is empty in the user settings, also pass
  `--settings '{"attribution":{"commit":"Co-Authored-By: <model name> <noreply@anthropic.com>"}}'`
  for that session only. Without it, a background session resumed on another
  model was told by the client to add no attribution line, and its commits
  lacked the trailer the contract asks for; resumed with it, they carried it.
  Seen on one run; fresh sessions added the trailer either way.

### Advisory `Stop` hook examples (unapplied)

Use `Stop` hooks to add deterministic cleanup, verification, and checkpoint
safeguards without turning this repository into an agent runtime. Always guard
with `continuationActive` (Antigravity `Stop` input) or `stop_hook_active`
(Claude Code `Stop` input) so a hook fires at most once per turn.

#### 1. Runtime & worktree cleanup `Stop` hook (Antigravity `~/.gemini/config/hooks.json`)

Warns when a running Docker container's name contains `task-` or `-test-` or a
linked git worktree lives under `/tmp` or matches `task-`. It cannot establish
ownership or run after a crash; verify ownership against the initial baseline
before stopping anything. Antigravity runs a hook in the directory of its
`hooks.json`, so the example takes the workspace from the `cwd` it is given.

```json
{
  "runtime-hygiene-audit": {
    "Stop": [
      {
        "type": "command",
        "command": "python3 -c 'import json,shutil,subprocess,sys; d=json.load(sys.stdin); c=[x for x in (subprocess.run([\"docker\",\"ps\",\"--format\",\"{{.Names}}\"],capture_output=True,text=True).stdout.splitlines() if shutil.which(\"docker\") else []) if \"task-\" in x or \"-test-\" in x]; wt=[l.split()[1] for l in subprocess.run([\"git\",\"worktree\",\"list\",\"--porcelain\"],capture_output=True,text=True,cwd=d.get(\"cwd\")).stdout.splitlines() if l.startswith(\"worktree \") and (\"/tmp/\" in l or \"task-\" in l)]; notes=([\"Task containers: \"+\", \".join(c)] if c else [])+([\"Temp worktrees: \"+\", \".join(wt)] if wt else []); print(json.dumps({\"decision\":\"continue\",\"reason\":\"; \".join(notes)+\". Clean up what you created or report unmerged work before stopping.\"}) if (notes and not d.get(\"continuationActive\")) else \"{}\")'",
        "timeout": 10
      }
    ]
  }
}
```

#### 2. Project verification gate `Stop` hook (Claude Code `.claude/settings.json`)

Scope this hook per project (not globally) with a fast, read-only verify
command. When local edits exist, it runs the check and blocks stopping if the
check fails or reports `NO TESTS FOUND` (e.g., `pytest` exit code `5`). For
Antigravity, return `{"decision": "continue", "reason": "..."}` and guard on
`continuationActive` (noting that Antigravity user hooks fail open on error).

```json
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 -c 'import json,subprocess,sys; d=json.load(sys.stdin); dirty=subprocess.run([\"git\",\"status\",\"--porcelain\"],capture_output=True,text=True).stdout.strip(); r=subprocess.run([\"pytest\",\"-q\",\"--tb=short\"],capture_output=True,text=True) if (dirty and not d.get(\"stop_hook_active\")) else None; msg=(\"NO TESTS FOUND (exit 5)\" if r.returncode==5 else \"Verification FAILED (exit \"+str(r.returncode)+\"):\\n\"+(r.stdout+r.stderr)[-1500:]) if (r and r.returncode!=0) else \"\"; print(json.dumps({\"decision\":\"block\",\"reason\":msg}) if msg else \"{}\")'",
            "timeout": 60
          }
        ]
      }
    ]
  }
}
```

#### 3. Incomplete-stop checkpoint reminder (unattended sessions)

For unattended projects, combine a dirty-tree check with the `Stop` hook above
(or a dedicated hook) to remind the agent once—if stopping with uncommitted
changes—to write its 5-section checkpoint (`Decisions`, `Outstanding
commitments`, `Failed approaches`, `Verification state`, `Next action`) to
`$TMPDIR` and include the summary in its final reply.

## Limits of these boundaries

- Workspace write permission still allows destructive edits inside the
  workspace; a subdirectory freeze requires an explicitly narrower, tested
  filesystem boundary.
- Worktrees isolate file changes, not credentials, shared Git metadata, ports,
  or running services.
- Shell command-pattern rules do not catch every equivalent script, interpreter,
  or API call.
- Hook schemas and enforcement differ by client: Codex excludes some paths and
  does not support blocking `PreToolUse` `ask`; Antigravity user/workspace
  `hooks.json` hooks log errors and **fail open** (only org-required
  `PreToolUse` hooks, sandbox refusals, and MCP/SDK policy hooks fail closed).
  Test any hook or permission rule with harmless denied probes before relying on
  it. [Codex hooks](https://learn.chatgpt.com/docs/hooks),
  [Claude hooks](https://code.claude.com/docs/en/hooks),
  [Antigravity hooks](https://antigravity.google/docs/hooks).
- Native session history stays with its client. Saved handoffs or historical
  instructions never override active host permissions.
