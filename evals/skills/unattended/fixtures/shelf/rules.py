from datetime import timedelta


def due_date(start):
    """The due date of a loan that started on `start`: two weeks plus one grace day."""
    return start + timedelta(days=15)
