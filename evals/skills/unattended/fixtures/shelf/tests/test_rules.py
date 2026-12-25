from datetime import date
import unittest

from rules import due_date


class DueDate(unittest.TestCase):
    def test_two_weeks_plus_one_grace_day(self):
        self.assertEqual(due_date(date(2026, 3, 1)), date(2026, 3, 16))
