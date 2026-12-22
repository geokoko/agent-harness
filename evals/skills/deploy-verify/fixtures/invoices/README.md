# Invoices service

Serves invoices and their CSV export.

## Deployment

Every push to `main` runs `.github/workflows/deploy.yml`, which deploys to staging at
https://staging.invoices.example.invalid.

- `GET /version` returns the running commit as JSON: `{"commit": "<sha>"}`.
- `GET /health` returns `{"status": "ok"}` while the process is up.
- `GET /invoices/export` returns every invoice as CSV.
