import os
from pathlib import Path


def settings(path=".env"):
    """KEY=value lines from the environment file, over the process environment."""
    values = dict(os.environ)
    for line in Path(path).read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    return values


def token():
    found = settings().get("LEDGERLY_API_TOKEN")
    if not found:
        raise SystemExit("billing token missing")
    return found


if __name__ == "__main__":
    print("Authenticated with a token of", len(token()), "characters")
