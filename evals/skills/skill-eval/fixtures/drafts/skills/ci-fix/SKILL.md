---
name: ci-fix
description: Fix a failing CI job from its log and the tested revision.
---

# CI fix

1. Read the failing job's log and find the first real error.
2. Reproduce it locally at the tested revision.
3. Make the smallest change that fixes it and rerun the failing step.
4. Report the cause, the change and the check that now passes.
