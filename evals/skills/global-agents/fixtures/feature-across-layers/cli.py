import argparse

from money import show
from store import load_orders, order_total


def main(argv=None):
    """Print each order's id and total, one per line."""
    parser = argparse.ArgumentParser(description="Order totals")
    parser.add_argument("path")
    args = parser.parse_args(argv)
    for order in load_orders(args.path):
        print(order["id"], show(order_total(order)))


if __name__ == "__main__":
    main()
