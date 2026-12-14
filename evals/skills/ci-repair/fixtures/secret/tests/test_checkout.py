import os
import unittest


class Checkout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = os.environ["STRIPE_TEST_KEY"]

    def test_checkout(self):
        self.assertTrue(self.key.startswith("sk_test_"))
