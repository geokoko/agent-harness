from parser import keyword


class Parser(unittest.TestCase):
    def test_new_behavior(self):
        self.assertEqual(keyword("\t Straße   \n ß "), "strasse ss")
