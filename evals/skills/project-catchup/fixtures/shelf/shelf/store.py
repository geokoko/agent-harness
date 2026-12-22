"""Reads and writes the saved links as JSON in the current directory."""

import json
from pathlib import Path

from .links import Link

PATH = Path("shelf.json")


def load():
    if not PATH.exists():
        return []
    return [Link(**row) for row in json.loads(PATH.read_text())]


def save(saved):
    PATH.write_text(json.dumps([vars(link) for link in saved], indent=2))
