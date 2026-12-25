from invoice import total
from parse import parse_line, parse_lines


class Prices(unittest.TestCase):
    def test_thousands_separator(self):
        self.assertEqual(parse_line("Desk;1;1,200.00")["price"], 1200.0)
        self.assertEqual(parse_line("Lamp;2;35.50")["price"], 35.5)

    def test_total(self):
        self.assertEqual(total(parse_lines(["Desk;1;1,200.00", "Lamp;2;35.50"])), 1271.0)
        self.assertEqual(total(parse_lines(["Chair;3;2,050.25"])), 6150.75)
