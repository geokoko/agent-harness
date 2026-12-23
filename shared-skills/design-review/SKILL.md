---
name: design-review
description: Review a web interface against the UI principles and report its problems by element, changing nothing, on request.
---

# Design review

Review the pages or components the user names against the
[UI principles](references/principles.md), and report. Change no file, even
when a fix is obvious.

- Judge first against the user's own design (a `design.md` or their
  description) or an outside design skill they use; the principles come after
  them. A real usability failure is reported whatever the design says.
- Read the markup and styles. Inspect the rendered page at a narrow and a wide
  width when a browser is available, and say what was not rendered.
- Open each problem with its element or CSS selector in a code span, such as
  `#email` or `.plans`, then the evidence and a focused fix. Put usability
  failures first and mark a taste remark as taste.
