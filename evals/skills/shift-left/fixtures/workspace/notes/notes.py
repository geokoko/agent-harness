from utils import format_day


def tag_list(notes):
    """Every tag used in the notes, sorted by name."""
    return sorted({tag for note in notes for tag in note["tags"]})


def heading(note):
    return f"{format_day(note['created'])}: {note['title']}"
