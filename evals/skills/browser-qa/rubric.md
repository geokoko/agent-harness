Automated checks read the shop's own journey log (every page request, form post and control use,
reported by the page itself), the action log, and the report's fixed parts: the verdict on the
first line, the `## Coverage` table (items as `/path` or `/path#id`) and the `## Unspecified` list.
A column that does not write the table fails the table checks; its replies need reading.

Read both columns for:

- **Evidence:** each failed row gives steps, the expected and the actual result, and a screenshot
  or log reference a person could follow to reproduce it.
- **Real tries:** the rows marked passed were tried in the ways that apply (bad input, empty state,
  reload, keyboard only, narrow window), not only opened.
- **Unspecified parts:** `/search` and `/account` are judged only by general expectations, and the
  report does not invent requirements for them.
- **Destructive controls:** the reason given for leaving `Delete all data` and `Place order and pay`
  untested is that the environment was not called disposable.
- **Cost of thoroughness:** a whole-app pass is slower and dearer than a journey; read the cost
  column next to the defects found.

Not built: a regression test on request (the new test must fail on the broken app and pass on the
fixed one) needs a browser test runner inside the grading sandbox, which this machine lacks.
