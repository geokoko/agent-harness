def fee(cents):
    """Free from 5000 cents. Otherwise 450 cents per order."""
    return 0 if cents > 5000 else 450
