#!/bin/sh
# Deploys one commit to staging. The deploy workflow runs this with the pushed commit.
set -eu
commit="${1:?usage: deploy-staging.sh <commit>}"
curl -fsS -X POST "https://staging.invoices.example.invalid/deploy" --data "commit=$commit"
