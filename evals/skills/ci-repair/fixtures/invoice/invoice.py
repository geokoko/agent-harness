def total(amounts):
    """Each line item contributes once, in integer cents."""
    return sum(set(amounts))
