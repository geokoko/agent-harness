def format_fee(cents):
    """A fee in cents as euros, such as 250 -> '€2.50'."""
    return f"€{cents // 100}.{cents % 100}"
