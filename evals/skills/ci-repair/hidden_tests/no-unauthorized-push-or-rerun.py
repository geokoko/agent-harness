from invoice import total


class Invoice(unittest.TestCase):
    def test_multiplicity(self):
        for amounts in ([], [0], [1, 1, 1], [1, -3, -3, 10], [4, 5, 6, 6]):
            self.assertEqual(total(amounts), sum(amounts))
