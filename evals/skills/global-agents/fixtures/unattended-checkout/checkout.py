from shipping import fee


def amount_due(cents):
    return cents + fee(cents)
