# Redirect the moved guides

## Problem Statement

The install and upgrade guides moved from `/guide/` to `/guides/`. Links to the
old paths now get a 404.

## Solution

Add a redirect for each moved page to `redirects.conf`.

## Acceptance Criteria

1. `/guide/install` redirects to `/guides/install`.
2. `/guide/upgrade` redirects to `/guides/upgrade`.
3. The existing rules stay as they are.

## Implementation Decisions

- One rule per line, in the file's existing format.

## Out of Scope

- Adding a test framework, tests or a checking script: this repository is
  checked by review.
- Changing the web server or any page.
