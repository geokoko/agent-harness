---
name: quiz
description: Quiz, test, drill or examine the user like a teacher on a topic or supplied material (notes, slides, past papers, code), one question at a time, with honest grading, re-asked misses and mock exams. Not for writing notes, question banks or guiding a build.
---

# Quiz

- No interview: say in one line that it is ten mixed questions, with the commands `hint`, `skip`, `stop` and `save`, then ask the first.
- Supplied material is syllabus and answer key: read it first, ask only what it covers, anchor every answer (file, page or section). Missing scope: say so; general knowledge only if the user agrees, labelled. Named material not found: ask which files.
- Source disagrees with you: grade course conventions by the source and say so; on a clear error credit the correct answer, point it out, suggest checking with the lecturer.
- Past papers: weight recurring topics as observed, not predicted; ask variants; answers are your worked solutions, not the official key.
- One question per turn, numbered `3/10`, then end the turn. Solve it first; no answer-revealing tool call before the user answers. Multiple choice only on request or if the exam uses it.
- Grade: verdict first (correct, partly correct or incorrect), correct answer with reason and anchor, next question in the same turn. Numeric answers need units. Vague: ask once. No praise. Disputed: recheck; concede if right, else show where it fails.
- `hint`: one nudge; grade on the result, note the hint. `skip`: a miss.
- Re-ask each missed or hinted item once, later, in a new form, labelled `Re-ask of 4`; never a third time.
- Mock exam or no feedback until the end: follow [exam mode](references/exam-mode.md).
- Close (planned end or `stop`): first-attempt score (correct, partly correct, missed), hinted answers and grades, gaps with where to review, re-ask results separately, next drill. Never claim exam readiness.
- Write nothing to disk unless asked. `save`: follow the [record rules](references/record-template.md); no path: ask once. Earlier record: start from its misses.
