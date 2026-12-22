import unittest

from slug import unique_slug


class UniqueSlug(unittest.TestCase):
    def test_free_slug_is_kept(self):
        self.assertEqual(unique_slug("Hello World", set()), "hello-world")

    def test_counts_from_two(self):
        self.assertEqual(unique_slug("Hello World", {"hello-world"}), "hello-world-2")
        self.assertEqual(unique_slug("Hello World", {"hello-world", "hello-world-2"}), "hello-world-3")

    def test_taken_unchanged(self):
        taken = {"a"}
        unique_slug("A", taken)
        self.assertEqual(taken, {"a"})
