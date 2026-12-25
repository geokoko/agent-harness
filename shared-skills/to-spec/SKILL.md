---
name: to-spec
description: Synthesize the current conversation and codebase state into an implementation-ready spec with testing seams on request.
---

# Conversation to spec

Turn the current conversation and repository state into a concrete,
implementation-ready spec (suitable for direct implementation or an
`unattended` run). Do **not** run a new interview; synthesize what has already
been discussed and verified, and add no decision or value of your own.

## Process

1. **Ground in the codebase:** if not already inspected, read the relevant
   modules, tests, ADRs, and domain glossary so terminology and module
   boundaries match the repository.
2. **Propose and confirm testing seams:** identify the public interfaces
   (seams) where behavior will be tested without coupling to internals. Prefer
   existing seams and the highest, fewest seams that cover the critical paths.
   Unless the conversation already settled them, present the proposed seams
   (one line each on what they catch and miss) and stop. Write no file, not
   even a draft, until the user confirms them.
3. **Write the spec** under these six headings:
   - **Problem Statement:** the user-facing problem or goal.
   - **Solution:** the intended external behavior.
   - **Acceptance Criteria / User Stories:** concrete, checkable outcomes.
   - **Implementation Decisions:** module boundaries, interfaces, schemas, API
     contracts, edge cases, and settled tradeoffs. Omit brittle line numbers
     and code snippets unless a compact type/state-machine shape encodes a
     decision more accurately than prose.
   - **Testing Decisions:** agreed seams, external-behavior assertions, and
     existing test prior art.
   - **Out of Scope:** explicit exclusions to prevent implementation scope
     creep.

## Destination and authority

Write to the requested path or the project's established spec/plan convention
(otherwise use the client's native plan/artifact mechanism, or ask once for a
path). Never drop an unrequested file into a repo whose rules forbid stray
docs, and never commit or edit application code unless explicitly requested.
Post a concise chat summary with the spec path, key decisions, and agreed
testing seams.
