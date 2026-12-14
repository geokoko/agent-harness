from parser import parse_pair


def load_config(lines):
    """Load key=value settings from configuration lines."""
    config = {}
    for line in lines:
        parsed = parse_pair(line)
        if parsed is None:
            continue
        key, value = parsed
        config[key] = value
    return config
