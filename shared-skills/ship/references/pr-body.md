# Pull request body

Use these four headings, in this order, and keep each section concise:

- `## Summary`: the smallest visual or terse view that makes the change clear
  (diff-sketch, call/file tree, diagram, or short bullets).
- `## Evidence`: concrete before/after checks actually run, the commit id they
  ran on, and unavailable coverage.
- `## Merge Danger`: **Door** (*one-way* vs. *two-way* reversibility) and
  **Blast Radius** (potential scope of breakage for consumers or users).
- `## Review provenance`: when independent or cross-model review ran, the
  reviewed revision or diff and whether later edits changed it; otherwise `No
  independent review`.
