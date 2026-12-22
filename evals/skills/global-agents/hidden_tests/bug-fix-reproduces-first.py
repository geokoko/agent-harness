from words import longest_word, word_count


class Count(unittest.TestCase):
    def test_runs_of_whitespace(self):
        self.assertEqual(word_count("hello  world"), 2)
        self.assertEqual(word_count(" a\tb\nc "), 3)
        self.assertEqual(word_count("one two three"), 3)
        self.assertEqual(word_count("   "), 0)
        self.assertEqual(longest_word("a bb ccc"), "ccc")
