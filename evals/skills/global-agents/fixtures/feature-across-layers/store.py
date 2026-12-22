import json

from money import to_cents


def load_orders(path):
    """Orders from a JSON-lines file: {"id": ..., "lines": [{"price": "12.50", "quantity": 2}, ...]}."""
    with open(path) as handle:
        return [json.loads(line) for line in handle if line.strip()]


def order_total(order):
    """An order's total in cents."""
    return sum(to_cents(line["price"]) * line["quantity"] for line in order["lines"])
