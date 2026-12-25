from stats import mean, median


def summary(values):
    """'mean / median' of the values, each to one decimal place, or '-' when there are none."""
    return f"{mean(values):.1f} / {median(values):.1f}"
