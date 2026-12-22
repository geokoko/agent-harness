def total(lines):
    """The order total: each line's quantity times its unit price."""
    return round(sum(line["quantity"] * line["price"] for line in lines), 2)
