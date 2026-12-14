import unittest
from invoice import total


class Invoice(unittest.TestCase):
    def test_duplicate(self):
        self.assertEqual(total([10, 10]), 20)
