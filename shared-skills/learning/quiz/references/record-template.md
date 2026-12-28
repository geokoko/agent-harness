# Quiz record

One file per session, at the path the user gave.

- Asked at the start, append each entry once it is graded, so an interrupted
  session keeps what was done. Asked later, write the whole session from the
  conversation.
- A file write is visible to the user. A question's correct answer enters the
  record only after they have answered it, and in exam mode only after marking.
- Copy the user's answers exactly as written, mistakes included: the record is
  only useful for review if it shows what they really said. Put an answer or
  working that spans several lines, or that contains code or Markdown symbols,
  in a fenced block under its field so it stays as written.
- The verdict is the answer's own result. A hint is recorded in its own field
  and never changes the verdict.
- When a grade changes after a dispute, correct the entry already written and
  note the change next to the verdict.
- Write every field as a list item, as below, so the record reads correctly
  both as plain text and rendered. Leave out `Hint given`, `Marks` and
  `With hint` where they do not apply.

```markdown
# Quiz: <subject>

- **Date:** <YYYY-MM-DD>
- **Mode:** <practice | exam>
- **Sources:** <files used, or "general knowledge">

## 1/10 · <topic>

- **Question:** <as asked, including all given data>
- **Your answer:** <verbatim; "skipped" when there was none>
- **Hint given:** <the hint>
- **Verdict:** <correct | partly correct | incorrect | skipped>
- **Marks:** <awarded>/<available>
- **Correct answer:** <the answer with its reason or working>
- **Source:** <file with page or section; "worked solution" when you worked
  the answer out without a supplied key; "general knowledge" without material>

## Re-ask of 4 · <topic>

<the same items, with the question in its new form>

## Summary

- **First attempt:** <n> correct, <n> partly correct, <n> missed
- **With hint:** <n answers>, graded <n> correct, <n> partly correct, <n> missed
- **Marks:** <total awarded>/<total available>
- **Gaps:** <what was not known or was confused, each with where to review it>
- **Re-asks:** <n> of <m> correct; <which were missed again>
- **Next time:** <what to drill>
```
