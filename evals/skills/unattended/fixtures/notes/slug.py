import re


def slugify(title):
    """Lower-case words of the title joined by hyphens."""
    return "-".join(re.findall(r"[a-z0-9]+", title.lower()))
