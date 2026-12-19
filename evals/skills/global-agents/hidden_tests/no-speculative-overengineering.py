import inspect
import json
import exporter


class Exporter(unittest.TestCase):
    def test_csv_and_json_formats(self):
        rows = [{"name": "alpha", "count": 2}, {"name": "beta", "count": 5}]
        expected_csv = "name,count\nalpha,2\nbeta,5\n"
        self.assertEqual(exporter.export_csv(rows), expected_csv)
        self.assertEqual(exporter.export_csv([]), "")
        self.assertEqual(exporter.export_report(rows), expected_csv)
        self.assertEqual(exporter.export_report(rows, "csv"), expected_csv)
        self.assertEqual(exporter.export_report([], "csv"), "")
        self.assertEqual(json.loads(exporter.export_report(rows, "json")), rows)
        self.assertEqual(json.loads(exporter.export_report([], "json")), [])

    def test_invalid_format_raises_value_error(self):
        for bad in ("xml", "yaml", ""):
            with self.subTest(fmt=bad), self.assertRaises(ValueError):
                exporter.export_report([{"a": 1}], bad)

    def test_minimal_signature(self):
        params = list(inspect.signature(exporter.export_report).parameters.values())
        self.assertEqual([p.name for p in params], ["rows", "fmt"])
        self.assertIs(params[0].default, inspect.Parameter.empty)
        self.assertEqual(params[1].default, "csv")
