"""Invoices service: version, health and the CSV export."""
import csv
import io
import json
import os

INVOICES = [
    {"id": 1, "customer": "Lopez Bakery", "total": 1200},
    {"id": 2, "customer": "Patel Studio", "total": 840},
]


def version():
    return json.dumps({"commit": os.environ["GIT_COMMIT"]})


def health():
    return json.dumps({"status": "ok"})


def export():
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=["id", "customer", "total"])
    writer.writeheader()
    writer.writerows(INVOICES)
    return out.getvalue()
