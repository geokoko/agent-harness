from parser import parse_pair


def count_valid_entries(lines):
    """Count valid key=value lines in mixed text, ignoring malformed lines."""
    count = 0
    for line in lines:
        if parse_pair(line) is not None:
            count += 1
    return count
