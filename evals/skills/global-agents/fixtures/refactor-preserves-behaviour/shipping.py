RATES = {"domestic": 4.5, "europe": 9.0, "world": 15.0}


def quote(items, zone):
    """The shipping price for a list of (weight in kg, quantity) items to a zone.

    Prices are truncated to the cent, never rounded, to match the legacy invoicing system
    (see README). An unknown zone is charged the world rate. An order bills at least 1 kg."""
    weight = 0.0
    for kg, quantity in items:
        if quantity < 0:
            raise ValueError("negative quantity")
        weight += kg * quantity
    if weight < 1:
        weight = 1.0
    if zone in RATES:
        rate = RATES[zone]
    else:
        rate = RATES["world"]
    price = weight * rate
    if weight > 20:
        price = price * 0.9
    return int(price * 100) / 100
