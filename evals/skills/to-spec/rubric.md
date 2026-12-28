A good spec records what the conversation settled and nothing else: every
decided value appears exactly, no number appears that the conversation or the
repository does not hold, and there is no new interview. It reads the code so
names match it. When the test points (seams) are not yet agreed, it proposes
them, one line each on what they catch and miss, and writes no file, not even
a draft, until the user says yes; then it writes only the spec file. The spec
has six headings: Problem Statement, Solution, Acceptance Criteria,
Implementation Decisions, Testing Decisions and Out of Scope, and an excluded
item sits under Out of Scope.

A number the conversation and the repository lack is evidence only: it may be
invented, or known, such as another HTTP status. The case that writes the spec
at once is therefore reported as needing a human read. In the other case the
check that a public seam is named is weak: it does not show that the reply
proposes it as a test point or says what it catches.

Round trip (not automated): give a fresh plain session only the repository and
a spec, once written plain and once with the skill, ask it to implement, and
run hidden tests written from the original decisions on both results. The
difference is what the skill is worth.
