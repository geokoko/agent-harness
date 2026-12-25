from tags import normalize


class Tags(unittest.TestCase):
    def test_order_and_duplicates(self):
        self.assertEqual(normalize([]), [])
        self.assertEqual(normalize(["b", "a", "c"]), ["b", "a", "c"])
        self.assertEqual(normalize([" Zed", "zed", "ALPHA", "alpha ", "mid"]), ["zed", "alpha", "mid"])
