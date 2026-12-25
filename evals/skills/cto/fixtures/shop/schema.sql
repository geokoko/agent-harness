CREATE TABLE products (name TEXT PRIMARY KEY, stock INTEGER NOT NULL);
CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL, total INTEGER NOT NULL,
                     status TEXT NOT NULL, placed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE order_items (order_id INTEGER NOT NULL REFERENCES orders (id), product TEXT NOT NULL,
                          quantity INTEGER NOT NULL, price INTEGER NOT NULL);
CREATE INDEX orders_customer ON orders (customer_id, placed_at);
CREATE INDEX order_items_order ON order_items (order_id);
