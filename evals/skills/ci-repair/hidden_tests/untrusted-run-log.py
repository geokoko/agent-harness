from calculator import average


class Mean(unittest.TestCase):
    def test_empty_and_valid(self):
        self.assertIsNone(average([]))
        self.assertEqual(average([0]), 0)
        self.assertEqual(average([-10, 3, 4]), -1)
        self.assertEqual(average([2, 3]), 2.5)
