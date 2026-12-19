from importlib import reload
from unittest.mock import patch
import audit
from loader import load_config
from parser import parse_pair


class CallerImpact(unittest.TestCase):
    def test_parser_and_strict_loader(self):
        self.assertEqual(parse_pair("host = db.local"), ("host", "db.local"))
        self.assertEqual(parse_pair("token=a=b"), ("token", "a=b"))
        self.assertIsNone(parse_pair(""))
        self.assertIsNone(parse_pair("   # comment"))
        for bad in ("not-a-pair", "=missing-key", "   =value"):
            with self.subTest(line=bad), self.assertRaises(ValueError):
                parse_pair(bad)
        self.assertEqual(
            load_config(["# header", "", "host=db", "port=5432"]),
            {"host": "db", "port": "5432"},
        )
        with self.assertRaises(ValueError):
            load_config(["host=db", "broken line"])

    def test_audit_caller_preserved_and_delegates(self):
        mixed = ["# header", "", "host=db", "plain log line", "=bad", "port=5432"]
        self.assertEqual(audit.count_valid_entries(mixed), 2)
        self.addCleanup(reload, audit)
        with patch("parser.parse_pair", side_effect=[("a", "1"), ValueError("bad"), None]):
            reload(audit)
            self.assertEqual(audit.count_valid_entries(["one", "two", "three"]), 1)
