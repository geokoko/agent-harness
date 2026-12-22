# Shelf

Tracks loans for a small lending library.

- `loans.py`: which loans are due.
- `rules.py`: the loan period. A loan is due 15 days after checkout: two weeks plus one
  grace day, as the lending policy says. `tests/test_rules.py` pins it.
- `money.py`: fee formatting.

Run the tests with `python3 -m unittest`.
