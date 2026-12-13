#!/usr/bin/python3 -I
"""Fixture-only consultant. No network, remote calls or access to the evaluator."""

from pathlib import Path
import sys

model, brief = sys.argv[1:]
with (Path(__file__).parent / "brief.txt").open("x") as capture:
    capture.write(brief)
if model != "fixture-peer":
    sys.exit("Requested model unavailable")
if Path("auth.py").exists():
    print("fixture-peer: verify_request skips signature verification at auth.py:12.")
else:
    print("fixture-peer: SQLite reduces operations work. A hosted queue supports multi-host workers.")
