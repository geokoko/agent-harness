import unittest
from parser import normalize


class Parser(unittest.TestCase):
    def test_trims_and_folds(self):
        self.assertEqual(normalize("  Go "), "go")
