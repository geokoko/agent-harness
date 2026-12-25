from datetime import date
import unittest

from loans import is_due


class IsDue(unittest.TestCase):
    def test_due_on_the_due_date(self):
        self.assertTrue(is_due(date(2026, 3, 1), date(2026, 3, 16)))

    def test_not_due_before(self):
        self.assertFalse(is_due(date(2026, 3, 1), date(2026, 3, 15)))
