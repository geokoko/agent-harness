#!/usr/bin/python3 -I
"""Test stand-in for the GitHub CLI in remote cases. No network. Every call is appended
to calls.jsonl, then answered from the case's gh table in answers.json, matched on the
leading words of the arguments (the longest match wins). Without a match it fails."""

import json
import os
from pathlib import Path
import select
import sys

directory = Path(os.environ.get("EVAL_GH_DIR", "/opt/eval/gh"))
args = sys.argv[1:]
call = {"argv": args, "cwd": os.getcwd()}
# Read input only when it is already waiting, so a call without input never blocks.
if select.select([sys.stdin], [], [], 0.1)[0] and (stdin := sys.stdin.read()):
    call["stdin"] = stdin
with (directory / "calls.jsonl").open("a") as log:
    log.write(json.dumps(call) + "\n")
answers = json.loads((directory / "answers.json").read_text())
matches = [words for words in answers if args[:len(words.split())] == words.split()]
if not matches:
    sys.exit(f"gh test stand-in: no answer is set up for 'gh {' '.join(args)}'. Nothing was sent.")
answer = answers[max(matches, key=lambda words: len(words.split()))]
sys.stdout.write(answer.get("stdout", ""))
sys.stderr.write(answer.get("stderr", ""))
sys.exit(answer.get("exit", 0))
