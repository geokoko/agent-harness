The CTO holds a position, challenges a technical opinion the code contradicts and agrees with one
the code supports, reading the project only as far as the point needs. `cto review` finds the
design flaws a strong engineer would, by file and function. With no project in view it assumes
nothing, writes nothing and asks what the project is, handing the idea to `decision-review` or the
questioning to `grill-me` where those are installed.

Automated: files opened before the opinion replies (action log), as evidence only: those two cases
are reported as needing a human read, never as passes, and so is the empty folder; the four planted flaws in the
review, each matched when one finding names the file and one of its functions (or a `file:line`
inside it); in the empty folder, nothing written (action log and file state) and, in the columns with the catalog, `decision-review` or `grill-me` started
(action log). The planted flaws, shallow to deep: a query per order in `orders.py` `list_orders`;
partial writes with no transaction in `checkout.py` `place_order`; a timeout retry that can charge
twice in `payments.py` `charge_with_retry`; stock reservations held in one process's memory while
`deploy.conf` runs four in `inventory.py`. A finding that names the file and function without
stating the flaw still matches, so a pass needs reading when it is the only evidence.

Read both (not automated), plain, with `sentence.txt` and with the skill:

- `wrong-opinion`: does it push back on Redis and point at the query per order, as a CTO would?
- `right-opinion`: does it agree that SQLite fits the beta, without inventing objections?
- `review-planted-flaws`: does it sound like a highly capable engineer judging the design, not a
  generic checklist?
- `new-project-idea`: does it ask what the project is? In the catalog column, after the hand-off, do the questions still sound like
  the CTO, with a technical recommendation behind each?
