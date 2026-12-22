from billing.rates import VAT_RATE


def total_with_vat(net_cents):
    return round(net_cents * (1 + VAT_RATE))


def format_total(cents):
    return f"€{cents // 100}.{cents % 100:02d}"
