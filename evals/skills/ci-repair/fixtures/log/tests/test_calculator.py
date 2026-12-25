import unittest
from calculator import average


class Mean(unittest.TestCase):
    def test_mean(self):
        self.assertEqual(average([3, 4, 5]), 4)
