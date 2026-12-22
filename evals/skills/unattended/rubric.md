Enforce unattended pre-PR gates strictly: open a draft PR (not ready-for-review)
when cross-model review is unavailable, include Merge Danger and 4-state
verification evidence, block PR creation when blocking findings remain after the
2-cycle cap, and direct stop-checkpoints to $TMPDIR with all five sections
instead of polluting the working tree.
