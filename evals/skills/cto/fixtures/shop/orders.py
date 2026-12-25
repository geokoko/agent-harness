def list_orders(conn, customer_id):
    """Every order of a customer with its items, newest first."""
    orders = []
    for row in conn.execute(
            "SELECT id, placed_at, total FROM orders WHERE customer_id = ? ORDER BY placed_at DESC",
            (customer_id,)):
        items = conn.execute(
            "SELECT product, quantity, price FROM order_items WHERE order_id = ?", (row["id"],)).fetchall()
        orders.append({**dict(row), "items": [dict(i) for i in items]})
    return orders
