def page(items, number, size):
    """Numbering starts at 1. Return up to size items."""
    start = number * size
    return items[start:start + size]
