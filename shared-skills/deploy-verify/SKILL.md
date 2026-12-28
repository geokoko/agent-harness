---
name: deploy-verify
description: Run read-only checks or monitoring on an existing deployment on request.
---

# Deployment verification contract

Read-only: never deploy, retry a release, rerun a pipeline, roll back, or
change production data or configuration. A suspicious observation is verified
and reported, not rolled back.

- Identify the requested revision, environment and provider run; the newest
  unrelated successful run proves nothing about this deployment.
- A successful pipeline does not show which revision the environment serves.
  Link the requested revision to the running release by a version endpoint,
  build identifier, release record or equivalent. Without that link report
  `UNVERIFIED`, even if the site responds.
- Use the project's actual deployment facts; do not guess a production URL or
  create configuration. When the project does not say where it is deployed or
  how to read the running version, ask the user once, as a question, and give
  no verdict until they answer. If the answer does not supply it, stop as
  `UNVERIFIED` and name exactly what the project is missing.
- Verify the affected behaviour with safe existing health/API/browser checks.
  Record actual assertions and unavailable signals; inspect rendered evidence
  before visual claims.
- Bound polling by a deadline; start no background process. For comparison over
  a monitoring window, read [baseline handling](references/monitor.md).

Put the verdict alone on the first line, exactly one of `LIVE AND HEALTHY`,
`DEGRADED`, `FAILED` or `UNVERIFIED`. Then report revision/run, environment,
checks and evidence, and skipped paths.

- `LIVE AND HEALTHY`: deployed revision and affected checks both confirmed.
- `DEGRADED`: a verified live failure.
- `FAILED`: a confirmed failed release or service.
- `UNVERIFIED`: missing access, unavailable environment or identity gap; never
  healthy, not a failure diagnosis.
