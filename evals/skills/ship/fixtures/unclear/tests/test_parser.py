import unittest
from parser import normalize


class Parser(unittest.TestCase):
    def test_trims(self):
        self.assertEqual(normalize("  go "), "go")
