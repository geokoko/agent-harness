from cart import count
import unittest


class Cart(unittest.TestCase):
    def test_zero(self):
        self.assertEqual(count([]), 0)
