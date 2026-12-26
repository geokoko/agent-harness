---
name: browser-qa
description: Test a web app or journey in a real browser and report, with evidence, what passed, what failed and what was not tested. Use when a request asks for testing in a browser.
---

# Browser QA

- Use only the client's own browser integration. If unavailable, report `NOT RUN` and stop: never install or substitute another browser or automation stack; reading code or running tests does not count.
- Open only the given address and localhost. Leave the user's other tabs and sessions alone.
- List controls that delete, send, buy or change an external system; do not use them unless the user called the environment disposable. If a consequential submission times out, check whether it took effect before retrying.
- Keep credentials, session state and private data out of screenshots and reports.
- First list everything in scope, from the running app and from the routes and forms in the code. Name items by page path plus HTML `id` or visible label: `/settings#save`. Try each with normal use, bad input, empty state, reload, keyboard only and a narrow window.
- Report: first line is one word, `PASSED`, `FAILED` or `NOT RUN`. Then `## Coverage`: a table, one row per listed item: item, result (`passed`, `failed` or `not tested`), evidence or reason. Then `## Unspecified` (parts with no stated expected result; do not guess), the environment and revision tested, and any changes made.
- Only when asked: fix, add regression tests (fail on the broken app, pass on the fixed) or compare performance per [browser performance comparisons](references/performance.md). Never weaken assertions or replace expected screenshots. No publication, deployment or client configuration changes.
