from report import summary


class Summary(unittest.TestCase):
    def test_no_values(self):
        self.assertEqual(summary([]), "-")

    def test_values(self):
        self.assertEqual(summary([1, 2, 3, 4]), "2.5 / 2.5")
        self.assertEqual(summary([2]), "2.0 / 2.0")
