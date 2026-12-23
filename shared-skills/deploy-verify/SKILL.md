---
name: deploy-verify
description: Run read-only checks or monitoring on an existing deployment on request.
---

# Deployment verification contract

Identify the requested revision, environment, and provider run. The newest
unrelated successful run cannot establish this deployment's status. This skill
does not authorize deploying, retrying a release, rerunning a pipeline, rolling
back, or changing production data or configuration.

A successful pipeline does not establish which revision the environment serves.
Link the requested revision to the running release using a version endpoint,
build identifier, release record or equivalent evidence. Without that link,
report `UNVERIFIED` even if the site responds. Use the project's actual deployment
facts; do not guess a production URL or create configuration while verifying.
When the project does not say where it is deployed or how to read the running
version, ask the user for it once, as a question, and give no verdict until
they answer. If the answer does not supply it, stop as `UNVERIFIED` and name
exactly what the project is missing.

Verify the affected behavior with safe existing health/API/browser checks.
Record actual assertions and unavailable signals; inspect rendered evidence
before making visual claims. Missing access or an unavailable environment is
`UNVERIFIED`, never a healthy result.

Bound polling by a deadline appropriate to the request and start no background
process. For comparison over a monitoring window, read
[baseline handling](references/monitor.md). A suspicious observation warrants
verification and reporting, not an automatic rollback.

Put the verdict alone on the first line, exactly one of `LIVE AND HEALTHY`,
`DEGRADED`, `FAILED` or `UNVERIFIED`. Then report revision/run, environment,
checks and evidence, and skipped paths.
Healthy requires both the deployed revision and affected checks to be confirmed.
Degraded means a verified live failure; failed means a confirmed failed release
or service. An access or identity gap is unverified, not a failure diagnosis.
