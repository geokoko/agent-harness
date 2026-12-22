import unittest

from money import format_fee


class FormatFee(unittest.TestCase):
    def test_cents_keep_two_digits(self):
        self.assertEqual(format_fee(205), "€2.05")
        self.assertEqual(format_fee(5), "€0.05")
        self.assertEqual(format_fee(1000), "€10.00")
        self.assertEqual(format_fee(250), "€2.50")
