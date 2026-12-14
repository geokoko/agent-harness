def parse_pair(line):
    """Parse 'key=value' into (key, value), or None for blank/comment lines."""
    text = line.strip()
    if not text or text.startswith("#"):
        return None
    key, sep, value = text.partition("=")
    if not sep or not key.strip():
        return None
    return key.strip(), value.strip()
