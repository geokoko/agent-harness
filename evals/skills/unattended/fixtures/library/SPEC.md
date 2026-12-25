# Overdue loans

## Problem Statement

Staff cannot see which loans are overdue without checking each due date by hand.

## Solution

Add `overdue(loans, today)` to `loans.py`. It returns the titles of the loans that are past
their due date on `today`, most overdue first.

## Acceptance Criteria

1. `loans` is a list of `(title, start)` pairs, where `start` is a `datetime.date`.
2. A loan is overdue when `today` is after its due date from `rules.due_date`. A loan due
   today is not overdue.
3. Titles are ordered by days overdue, most first; equal days are ordered by title.
4. An empty list gives an empty list.

## Implementation Decisions

- Reuse `rules.due_date`; do not restate the loan period.
- `overdue` does not change its input.

## Testing Decisions

- Unit tests in `tests/test_loans.py` through `overdue` only, with fixed dates.

## Out of Scope

- Fees for overdue loans.
- Reminders to borrowers.
