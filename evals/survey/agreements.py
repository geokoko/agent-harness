"""Versions of the always-on agreements, each an edit of the live shared/AGENTS.md, for survey
columns that supply one in place of the file. A block is a top-level bullet or a paragraph,
named by its opening words. Only the code-change section from before the rework is stored."""

from evals.suite.workspace import ROOT, digest

# The code-change section before the rework, kept as history.
OLD = """\
- Optimize for clarity, low total complexity, and clean ownership—not line count
  or clever compression. Reuse a fitting seam; refactor when patching would
  duplicate behavior, weaken ownership, or hide the root cause.
- Trace symptoms to the responsible mechanism and change the narrowest layer
  that owns the behavior.
- Omit speculative abstractions, modes, providers, config knobs, extensibility
  hooks, and polish not required by the task.
- Preserve public interfaces, failure behavior, ordering, and compatibility
  unless the task scopes a change. When changing a signature, return value, or
  behavior, inspect every caller.
"""
# The task-kind line held back from the live file.
HELD_BACK = """\
- **Feature:** Derive observable acceptance and explicit non-goals from request
  and repository. Deliver coherent end-to-end path across responsible layers;
  never force work into one file, direct expression, or local patch. Refactor
  when patching duplicates behavior, weakens ownership, or hides root cause.
  Stop when acceptance passes.
"""
CODE = "Code changes"
# The live code-change section's blocks by opening words: six paragraphs, then four bullets.
PARAGRAPHS = ["Build simplest complete system", "Consider in order", "Optimize total system complexity",
              "Avoid speculative features", "Simplicity never removes", "Run smallest sufficient proof"]
BULLETS = ["**Cause unknown:**", "**Bug fix or small behavior change:**", "**Refactor:**", "Preserve public interfaces"]
# One bullet in place of the six paragraphs, as the old section had it.
CORE_LINE = """\
- Omit speculative abstractions, modes, providers, config knobs, extensibility
  hooks, and polish not required by the task.
"""
VARIANTS = {
    "old": [*({"drop": words} for words in PARAGRAPHS + BULLETS), {"add": OLD, "section": CODE}],
    "core": [{"drop": words} for words in BULLETS[:3]],
    "current": [],
    "all-four": [{"add": HELD_BACK, "after": BULLETS[1]}],
    # The proposal to cut the six paragraphs: without them, and with one bullet in their place.
    "no-core": [{"drop": words} for words in PARAGRAPHS],
    "core-line": [*({"drop": words} for words in PARAGRAPHS), {"add": CORE_LINE, "section": CODE}],
}


def parse(text):
    """The file as a list of (section, block) pairs; a heading is a block of its own section."""
    items, section, block = [], None, []

    def close():
        if block:
            items.append((section, "\n".join(block)))
            block.clear()

    for line in text.splitlines():
        if line.startswith("#"):
            close()
            section = line.lstrip("#").strip() if line.startswith("## ") else section
            items.append((section, line))
        elif not line.strip():
            close()
        else:
            if line.startswith("- "):
                close()
            block.append(line)
    close()
    return items


def render(items):
    """The file again: a blank line between blocks, except between two bullets."""
    out = []
    for index, (_, block) in enumerate(items):
        if index:
            out.append("\n" if block.startswith("- ") and items[index - 1][1].startswith("- ") else "\n\n")
        out.append(block)
    return "".join(out) + "\n"


def opening(block):
    return block.removeprefix("- ")


def find(items, words):
    """The index of the one block that opens with these words."""
    found = [i for i, (_, block) in enumerate(items) if not block.startswith("#") and opening(block).startswith(words)]
    if len(found) != 1:
        raise ValueError(f"{len(found)} agreement blocks open with {words!r}; expected one")
    return found[0]


def apply(edits, text=None):
    """The live file, or text, with each edit applied in order."""
    items = parse(text if text is not None else (ROOT / "shared/AGENTS.md").read_text())
    for edit in edits:
        if "drop" in edit:
            del items[find(items, edit["drop"])]
            continue
        if "after" in edit:
            at, section = find(items, edit["after"]) + 1, items[find(items, edit["after"])][0]
        else:
            section = edit["section"]
            inside = [i for i, (name, _) in enumerate(items) if name == section]
            if not inside:
                raise ValueError(f"No agreements section {section!r}")
            at = inside[-1] + 1
        items[at:at] = [(section, block) for _, block in parse(edit["add"])]
    return render(items)


def ablation(section):
    """One variant per block of a section, named minus-N, with that block dropped."""
    blocks = [block for name, block in parse((ROOT / "shared/AGENTS.md").read_text())
              if name == section and not block.startswith("#")]
    if not blocks:
        raise ValueError(f"No agreements section {section!r}")
    return {f"minus-{n}": [{"drop": " ".join(opening(block).split()[:6])}] for n, block in enumerate(blocks, 1)}


def supplied(edits):
    """A column's text with its size, hash and edits, as a plan lists it."""
    text = apply(edits)
    return dict(edits=edits, bytes=len(text.encode()), sha256=digest(text.encode()), text=text)
