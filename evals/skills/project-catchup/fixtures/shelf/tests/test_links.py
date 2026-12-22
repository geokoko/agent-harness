import unittest

from shelf.links import add, by_tag


class Links(unittest.TestCase):
    def test_add_keeps_one_copy(self):
        saved = add(add([], "https://example.com", "reading"), "https://example.com", "reading")
        self.assertEqual(len(saved), 1)

    def test_by_tag(self):
        saved = add([], "https://example.com", "reading")
        self.assertEqual(by_tag(saved, "work"), [])
