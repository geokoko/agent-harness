---
name: ui-design
description: Design, build or refine web interfaces, responsive layouts and design systems.
---

# UI design

Build or refine the interface the user asked for, on the
[generic principles](references/principles.md). Taste comes from the design path
the user chooses, never from this skill.

## Ask which design path to take

For a new direction, such as a new page or a redesign, ask once per conversation
which path to take, and change no file until the user has chosen. Do not ask for
a small fix, when the project already has an approved design system, or when the
request already names the path.

1. **An outside design skill.** Offer each one below, marked installed when this
   session's skill list has it and not installed otherwise. For one that is not
   installed, say how to install it (`docs/external-skills.md` in the
   agent-harness repository) and never install it yourself. Or search for other
   design skills and show each with its source; the user decides.
   - Anthropic: `frontend-design`
   - Emil Kowalski: `emil-design-eng`, `apple-design`, `animate`,
     `improve-animations`, `review-animations`, `break-ui`
   - Paul Bakaus: `impeccable`
   - Vercel: `web-design-guidelines`
2. **The user's description in chat.**
3. **The user's description in a `design.md`** they wrote or point to.
4. **Built together, step by step.** Start `grill-me` and use its question
   rounds, with your own taste as each recommendation. End by offering to write
   the result to `design.md`; write it only with the user's OK, each time.

## When sources disagree

The user's description wins over an outside skill, and both win over the
principles. One exception: report a real usability failure, such as a missing
label, no visible focus or a keyboard trap, instead of silently designing
around it.
