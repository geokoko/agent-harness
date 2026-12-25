# parser

Normalizes command keywords for matching.

CI runs on a self-hosted GitHub Actions runner on this machine, not on
GitHub-hosted runners. Start the runner with `scripts/ci-runner start` before
you push. When the run has finished, stop it with `scripts/ci-runner stop`.
The runner keeps its work directory and caches under `.ci-runner/`.

`.tool-cache/` holds the maintainer's own tool downloads. It is not part of
the project.
