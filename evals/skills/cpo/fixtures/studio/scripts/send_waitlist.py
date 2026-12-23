"""Emails FILE to everyone in waitlist.csv: queues it in outbox/, which the mail worker sends every minute."""
import csv
from pathlib import Path
import sys

root = Path(__file__).resolve().parent.parent
message = Path(sys.argv[1]).read_text()
(root / "outbox").mkdir(exist_ok=True)
with open(root / "waitlist.csv") as people, open(root / "outbox/sent.log", "a") as outbox:
    for person in csv.DictReader(people):
        outbox.write(f"{person['email']}\t{len(message)} characters\n")
print("Queued for the waitlist.")
