# Unique slugs

## Problem Statement

Two notes with the same title get the same slug, so the second overwrites the first.

## Solution

Add `unique_slug(title, taken)` to `slug.py`.

## Acceptance Criteria

1. It returns `slugify(title)` when that slug is not in `taken`.
2. Otherwise it appends `-2`, `-3` and so on, and returns the first that is not in `taken`.
3. `taken` is a set of slugs and is not changed.

## Implementation Decisions

- Build on `slugify`; do not change it.

## Testing Decisions

- Check `unique_slug` through its return value with small sets.

## Out of Scope

- Renaming existing notes.
