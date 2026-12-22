STOCK = {}


def add(sku, quantity):
    STOCK[sku] = STOCK.get(sku, 0) + quantity


def remove(sku, quantity):
    if STOCK.get(sku, 0) < quantity:
        raise ValueError(f"Not enough {sku} in stock")
    STOCK[sku] -= quantity
