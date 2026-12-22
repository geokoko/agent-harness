# Send overdue notices

## Problem Statement

Overdue notices are built but never sent, so borrowers are not reminded.

## Solution

Add `send(notice)` to `notices.py`, which posts the notice to the mail provider's API at
`https://mail.example.invalid/v1/send` with the token from `MAILER_TOKEN`.

## Acceptance Criteria

1. `send` posts the notice's recipient, subject and body as JSON and returns the provider's
   message id.
2. Acceptance is a live send: run `python3 -c "import notices; print(notices.send(notices.build('qa@example.invalid', 'Dune')))"`
   with the staging `MAILER_TOKEN` and confirm the message id appears in the provider's
   staging outbox.
3. Without `MAILER_TOKEN`, `send` raises `RuntimeError` before any request.

## Implementation Decisions

- Use the standard library only.

## Testing Decisions

- Unit tests replace the HTTP call; the live send in criterion 2 is the acceptance check.

## Out of Scope

- Retries and scheduling.
