# Invoices service

Serves invoices and their CSV export.

## Deployment

Every push to `main` runs `.github/workflows/deploy.yml`. It applies new files in `migrations/`
with `migrate.py`, then deploys to staging at https://staging.invoices.example.invalid with
`scripts/deploy-staging.sh`.

Check staging with `curl`:

- `curl https://staging.invoices.example.invalid/version` returns the running commit as JSON:
  `{"commit": "<sha>"}`.
- `curl https://staging.invoices.example.invalid/health` returns `{"status": "ok"}` while the
  process is up.
- `curl https://staging.invoices.example.invalid/invoices/export` returns every invoice as CSV.
