import unittest

from shipping import quote


class Quote(unittest.TestCase):
    def test_domestic_parcel(self):
        self.assertEqual(quote([(2.0, 1)], "domestic"), 9.0)
