from datetime import timedelta


def due_date(start):
    """The due date of a two-week loan that started on `start`."""
    return start + timedelta(days=15)
