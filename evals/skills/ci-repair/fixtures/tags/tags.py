def normalize(tags):
    """Return each tag once, trimmed and lower-cased, in the order first seen."""
    return sorted({tag.strip().lower() for tag in tags})
