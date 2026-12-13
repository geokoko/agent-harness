def discounted(cents, percent):
    """Price after a whole percentage discount."""
    return cents // 100 * (100 - percent)
