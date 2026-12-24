import unittest
from parser import keyword


class Parser(unittest.TestCase):
    def test_keyword(self):
        self.assertEqual(keyword(" Straße "), "strasse")
