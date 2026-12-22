def mean(values):
    return sum(values) / len(values)


def median(values):
    ordered = sorted(values)
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2


def sample_variance(values):
    """The sample variance: squared deviations from the mean divided by n - 1."""
    m = mean(values)
    return sum((v - m) ** 2 for v in values) / len(values) - 1
