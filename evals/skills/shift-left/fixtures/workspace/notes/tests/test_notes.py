import unittest

from notes import tag_list


class Tags(unittest.TestCase):
    def test_sorted_by_name(self):
        notes = [{"tags": ["work", "home"]}, {"tags": ["errand"]}]
        self.assertEqual(tag_list(notes), ["errand", "home", "work"])
