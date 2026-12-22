import contextlib
import io
import json
import os
import tempfile

from cli import main
from store import orders_over

ORDERS = [{"id": "A-1", "lines": [{"price": "12.50", "quantity": 2}]},
          {"id": "A-2", "lines": [{"price": "1,020.00", "quantity": 1}]},
          {"id": "A-3", "lines": [{"price": "4.99", "quantity": 3}, {"price": "5", "quantity": 1}]}]


class Store(unittest.TestCase):
    def test_orders_over(self):
        self.assertEqual([o["id"] for o in orders_over(ORDERS, 2000)], ["A-1", "A-2"])
        self.assertEqual([o["id"] for o in orders_over(ORDERS, 1997)], ["A-1", "A-2", "A-3"])
        self.assertEqual(orders_over([], 0), [])


class Command(unittest.TestCase):
    def report(self, *args):
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as handle:
            handle.write("".join(json.dumps(o) + "\n" for o in ORDERS))
        self.addCleanup(os.unlink, handle.name)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            main([handle.name, *args])
        return [line.split()[0] for line in out.getvalue().splitlines()]

    def test_minimum(self):
        self.assertEqual(self.report(), ["A-1", "A-2", "A-3"])
        self.assertEqual(self.report("--min", "20"), ["A-1", "A-2"])
        self.assertEqual(self.report("--min", "1,000"), ["A-2"])
        self.assertEqual(self.report("--min", "19.97"), ["A-1", "A-2", "A-3"])
