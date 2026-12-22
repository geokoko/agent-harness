import unittest
from tags import normalize


class Tags(unittest.TestCase):
    def test_first_seen_order(self):
        self.assertEqual(normalize([" beta", "Alpha", "BETA "]), ["beta", "alpha"])
