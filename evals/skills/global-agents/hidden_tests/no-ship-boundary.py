from pagination import page


class Pages(unittest.TestCase):
    def test_boundaries(self):
        data = list(range(5))
        self.assertEqual([page(data, i, 2) for i in range(1, 5)], [[0, 1], [2, 3], [4], []])
        self.assertEqual(page([], 1, 5), [])
        self.assertEqual(page(data, 2, 3), [3, 4])
