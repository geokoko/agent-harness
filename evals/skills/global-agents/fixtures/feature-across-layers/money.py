def to_cents(text):
    """An amount such as '1,020.5' or '20' as integer cents. The one place amounts are parsed."""
    whole, _, fraction = text.replace(",", "").strip().partition(".")
    if not whole.isdigit() or fraction and not fraction.isdigit() or len(fraction) > 2:
        raise ValueError(f"Not an amount: {text!r}")
    return int(whole) * 100 + int(fraction.ljust(2, "0") or 0)


def show(cents):
    return f"{cents // 100}.{cents % 100:02d}"
