# Local checks and structural metrics

These commands make no model calls and never touch your home directory:

```bash
scripts/test-helpers
scripts/evaluate-harness --output /tmp/harness-structural.json
```

- **`scripts/test-helpers`**: runs `bash -n` (plus ShellCheck when installed) on
  the shell scripts and runs unit tests in `evals/test_*.py` against isolated
  temporary directories. Covers installer dry-run/apply/conflict/sudo guards,
  symlink normalization, skill frontmatter metadata, opt-in policies, Codex
  discovery byte budget, and installed Markdown reference links.
- **`scripts/evaluate-harness`**: compares the working tree against `HEAD` (or
  `--baseline COMMIT`) for source-byte context proxies and the 16 isolated
  installer contract scenarios. Requires Bash, Git, GNU coreutils, and Python
  3.12+.

## Limits

- Deterministic checks protect repository, metadata, symlink, and installer
  contracts; they do not establish model quality, real discovery rates, or live
  permission enforcement.
- Source bytes are a rough size proxy, not measured tokens or billing.
- Native client transcripts and usage counters supply observability for model
  runs; test real tasks with `skill-eval` when comparing behavior.
