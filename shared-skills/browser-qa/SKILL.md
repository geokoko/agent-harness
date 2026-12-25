---
name: browser-qa
description: Test a web app or journey in a real browser and report, with evidence, what passed, what failed and what was not tested. Use when a request asks for testing in a browser.
---

# Browser QA

Test like a tester in a real browser and report what failed, with evidence.
Fix the app or add regression tests only when that is requested.

## Browser and boundaries

- **Use the client's own browser integration:** Claude in Chrome in Claude
  Code, the Chrome integration in Codex, the built-in browser (or a configured
  Chrome MCP) in Antigravity. Follow its current tools and instructions. If it
  is unavailable, report `NOT RUN` and stop: never install or substitute
  another browser or automation stack. Reading code and running existing tests
  do not show that the app works in a browser.
- **Stay on the app under test:** open only the address you were given and
  localhost. Do not follow links to other sites, and leave the user's other
  tabs and sessions alone.
- **Leave destructive controls alone:** list every control that deletes,
  sends, buys or changes an external system, but do not use it unless the user
  called the environment disposable. If a consequential submission times out,
  check whether it took effect before retrying.
- Keep credentials, session state and private data out of screenshots and
  reports.

## What to test

With no narrower target, test the whole app. A named journey is tested in
full: its main path, its other paths and its failure paths.

Before testing, list everything in scope from two sources: clicking through
the running app, and reading its routes and forms in the code. Each catches
parts the other misses. Name a page by its path and a control by its page path
and HTML `id`, or its visible label when it has none: `/settings#save`.

Try each item in every way that applies: normal use, bad input, empty state,
reload, keyboard only and a narrow window. Check the resulting state and data,
not only the click or the page load; after a save, reload and check again.

Expected results come from the request or a spec, such as one written with
`to-spec`. When nothing states what a part should do, do not guess: list it
under `## Unspecified` and judge it only by general expectations—no errors,
data survives a reload, bad input is refused.

## Report

The first line is one word: `PASSED` (every tested item passed), `FAILED` (at
least one failed) or `NOT RUN` (the browser or the app could not be used).

Then `## Coverage`: a table with one row for every listed item, giving the
item, its result (`passed`, `failed` or `not tested`) and the evidence—steps,
expected and actual result, screenshot—or the reason it was not tested. An
item missing from the table makes the run a failure. Then `## Unspecified`,
the environment and revision tested, and any changes made.

## Regression tests and fixes, on request

A regression test follows the project's conventions, asserts the
user-observable outcome, and is shown to fail on the broken app and pass on the
fixed one. A recorded click script without outcome assertions is not a
regression test. An authorized fix repairs the cause; re-run the affected
journey afterwards. Never weaken assertions or replace expected screenshots to
turn a failure green. Testing authorizes no publication, deployment or change
to personal client configuration.

Compare browser performance only when asked, following
[browser performance comparisons](references/performance.md).
