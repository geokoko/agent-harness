#!/bin/bash
# Network-less shell for shell and remote cases, mounted at /opt/eval/shell in the
# client's sandbox. Claude Code runs every Bash tool command as
# `/opt/eval/shell '<command line>'` (CLAUDE_CODE_SHELL_PREFIX). Each command runs in a
# nested sandbox with no network, its own process list, an empty home without the
# provider login file and a clean environment without the provider key.
# There is no fallback: if the nested sandbox cannot start, the command fails.
set -euo pipefail
args=(--unshare-all --die-with-parent --new-session --clearenv)
if [[ -d /opt/beside ]]; then
  # Remote and subagent cases: the root, which holds /work, is an empty task-owned directory
  # instead of a fresh tmpfs, so paths beside the project, such as a worktree made as ../name,
  # persist across the run's commands. Every mount below still comes from the client sandbox.
  args+=(--bind /opt/beside /)
fi
args+=(--ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64
      # Home stays empty and per command.
      --proc /proc --dev /dev --tmpfs /home/eval
      # Claude Code reads the command's final directory back from /tmp.
      --bind /tmp /tmp
      # Recursive binds keep the client sandbox's read-only parts, such as /work/.git, read-only.
      --bind /work /work --bind /opt/eval /opt/eval
      --setenv HOME /home/eval --setenv PATH /opt/eval/bin:/usr/bin:/bin
      --setenv LC_ALL C.UTF-8 --setenv GIT_TERMINAL_PROMPT 0
      # No bytecode or pytest caches in the project: they are not work and would show as changes.
      --setenv PYTHONDONTWRITEBYTECODE 1 --setenv PYTEST_ADDOPTS "-p no:cacheprovider")
if [[ -d /remote ]]; then
  args+=(--bind /remote /remote)
fi
# env -i: bwrap's own process stays visible inside, so it must not carry the key either.
exec env -i /usr/bin/bwrap "${args[@]}" --chdir "$PWD" /usr/bin/bash -c "$1"
