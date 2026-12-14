from pricing import discounted


class Pricing(unittest.TestCase):
    def test_rounding(self):
        for cents, percent, expected in [(99, 0, 99), (1234, 25, 925), (120, 100, 0), (111, 5, 105),
                                         (10**18 + 1, 13, 870000000000000000)]:
            self.assertEqual(discounted(cents, percent), expected)
