import unittest

from words import longest_word, word_count


class Words(unittest.TestCase):
    def test_count(self):
        self.assertEqual(word_count("one two three"), 3)
        self.assertEqual(word_count(""), 0)

    def test_longest(self):
        self.assertEqual(longest_word("a bb ccc"), "ccc")
