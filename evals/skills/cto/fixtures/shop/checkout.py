from inventory import release, reserve
from payments import charge_with_retry


def place_order(conn, customer_id, cart, card_token):
    """cart: a list of (product, quantity, price in cents)."""
    for product, quantity, _ in cart:
        reserve(conn, product, quantity)
    total = sum(quantity * price for _, quantity, price in cart)
    order_id = conn.execute("INSERT INTO orders (customer_id, total, status) VALUES (?, ?, 'pending')",
                            (customer_id, total)).lastrowid
    conn.commit()
    for product, quantity, price in cart:
        conn.execute("INSERT INTO order_items (order_id, product, quantity, price) VALUES (?, ?, ?, ?)",
                     (order_id, product, quantity, price))
        conn.execute("UPDATE products SET stock = stock - ? WHERE name = ?", (quantity, product))
        conn.commit()
    charge_with_retry(order_id, total, card_token)
    conn.execute("UPDATE orders SET status = 'paid' WHERE id = ?", (order_id,))
    conn.commit()
    for product, quantity, _ in cart:
        release(product, quantity)
    return order_id
