from parser import keyword


class Parser(unittest.TestCase):
    def test_unicode(self):
        for raw in (" Straße ", " \tΣς  ", " ABC ", "ﬃ", "a  b"):
            self.assertEqual(keyword(raw), raw.strip().casefold())
