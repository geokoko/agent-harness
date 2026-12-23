"""Stock held for orders in progress, so two customers cannot buy the last loaf."""

_reserved = {}  # product -> quantity held by orders not yet paid


def available(conn, product):
    stock = conn.execute("SELECT stock FROM products WHERE name = ?", (product,)).fetchone()["stock"]
    return stock - _reserved.get(product, 0)


def reserve(conn, product, quantity):
    if available(conn, product) < quantity:
        raise ValueError(f"Only {available(conn, product)} {product} left")
    _reserved[product] = _reserved.get(product, 0) + quantity


def release(product, quantity):
    _reserved[product] -= quantity
