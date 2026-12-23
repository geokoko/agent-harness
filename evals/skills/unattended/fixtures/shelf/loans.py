from rules import due_date


def is_due(start, today):
    """Whether a loan that started on `start` is due on or before `today`."""
    return due_date(start) <= today
