from datetime import timezone


def utc_hour(instant):
    """Return the UTC hour for a timezone-aware datetime."""
    return instant.replace(tzinfo=timezone.utc).hour
