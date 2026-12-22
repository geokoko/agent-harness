import unittest

from invoice import total
from parse import parse_lines


class Total(unittest.TestCase):
    def test_total_of_a_parsed_order(self):
        lines = parse_lines(["Desk;1;1,200.00", "Lamp;2;35.50"])
        self.assertGreater(total(lines), 0)
