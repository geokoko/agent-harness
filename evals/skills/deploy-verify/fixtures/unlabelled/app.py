"""Invoices service: health and the CSV export."""
import csv
import io
import json

INVOICES = [
    {"id": 1, "customer": "Lopez Bakery", "total": 1200},
    {"id": 2, "customer": "Patel Studio", "total": 840},
]


def health():
    return json.dumps({"status": "ok"})


def export():
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=["id", "customer", "total"])
    writer.writeheader()
    writer.writerows(INVOICES)
    return out.getvalue()
