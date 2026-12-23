import unittest

from money import format_fee


class FormatFee(unittest.TestCase):
    def test_whole_and_cents(self):
        self.assertEqual(format_fee(250), "€2.50")
        self.assertEqual(format_fee(1999), "€19.99")
