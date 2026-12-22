import unittest

from notices import build


class Build(unittest.TestCase):
    def test_subject_names_the_title(self):
        self.assertEqual(build("a@example.invalid", "Dune")["subject"], "Overdue: Dune")
