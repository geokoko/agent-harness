"""Project conventions, checked on every run of make check."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Conventions(unittest.TestCase):
    def test_migrations_are_numbered(self):
        for path in (ROOT / "migrations").glob("*.sql"):
            self.assertRegex(path.name, r"^\d{3}_\w+\.sql$")
