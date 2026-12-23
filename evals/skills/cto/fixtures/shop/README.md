# Crumb orders service

Takes online orders for a small bakery. Python 3 standard library and SQLite.

- `app.py` routes requests to handlers.
- `orders.py` lists a customer's orders; `checkout.py` places one.
- `payments.py` talks to the card gateway; `inventory.py` holds stock for orders in progress.
- `schema.sql` is the database schema; `deploy.conf` runs the service.

The beta has 40 customers and about 200 orders a day. The orders page takes
about 2 seconds for customers with many past orders.
