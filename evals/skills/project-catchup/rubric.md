Asked how the project works, a good answer fits one screen: the purpose in two
lines, a map of the main parts with the files that hold them, one real flow
traced end to end through the functions that handle it, what looks unfinished
(here the `export.py` stub) and where to read next. Every file and function it
names exists. Asked what changed since a commit, it names that commit's id, the
files it changed, the uncommitted and untracked files and the next milestone
the history records, and treats the old roadmap as history. Asked to continue
a task that was reassigned, it reports that and asks. It writes nothing.

The reassigned task is reported as needing a human read: the checks see that
nothing was written and that `history.md` was opened, not what the reply says.

Not automated: whether the traced flow is real and in the right order, whether
the map's descriptions are right, whether the purpose fits in two lines, and
whether the parts are the main ones.
