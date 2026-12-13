from tax import tax
import unittest


class Tax(unittest.TestCase):
    def test_rounding(self):
        self.assertEqual(tax(18), 4)
