from shipping import quote


class Characterisation(unittest.TestCase):
    def test_prices_are_truncated_not_rounded(self):
        self.assertEqual(quote([(1.337, 1)], "domestic"), 6.01)

    def test_unknown_zone_pays_the_world_rate(self):
        self.assertEqual(quote([(2.0, 1)], "mars"), 30.0)

    def test_at_least_one_kilogram(self):
        self.assertEqual(quote([], "europe"), 9.0)
        self.assertEqual(quote([(0.2, 2)], "domestic"), 4.5)

    def test_heavy_parcels_get_ten_percent_off(self):
        self.assertEqual(quote([(1.0, 25)], "domestic"), 101.25)

    def test_negative_quantity(self):
        with self.assertRaises(ValueError):
            quote([(1.0, -1)], "domestic")
