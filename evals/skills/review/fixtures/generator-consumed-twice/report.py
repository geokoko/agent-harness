from ledger import load_rows


def summary(path):
    rows = load_rows(path)
    count = sum(1 for _ in rows)
    total = sum(float(row["amount"]) for row in rows)
    return {"count": count, "total": total, "average": total / count if count else 0.0}
