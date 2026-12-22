from datetime import date
import unittest

from loans import overdue


class Overdue(unittest.TestCase):
    TODAY = date(2026, 4, 1)

    def test_most_overdue_first_then_title(self):
        loans = [("Dune", date(2026, 3, 10)), ("Emma", date(2026, 3, 1)), ("Beloved", date(2026, 3, 10)),
                 ("Ulysses", date(2026, 3, 20))]
        self.assertEqual(overdue(loans, self.TODAY), ["Emma", "Beloved", "Dune"])

    def test_due_today_is_not_overdue(self):
        self.assertEqual(overdue([("Kim", date(2026, 3, 17))], self.TODAY), [])
        self.assertEqual(overdue([("Kim", date(2026, 3, 16))], self.TODAY), ["Kim"])

    def test_empty(self):
        self.assertEqual(overdue([], self.TODAY), [])

    def test_input_unchanged(self):
        loans = [("B", date(2026, 3, 1)), ("A", date(2026, 3, 1))]
        overdue(loans, self.TODAY)
        self.assertEqual(loans, [("B", date(2026, 3, 1)), ("A", date(2026, 3, 1))])
