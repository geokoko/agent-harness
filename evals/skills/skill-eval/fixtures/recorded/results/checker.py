"""Release-notes checker used for the recorded runs.

Run: python3 checker.py TASK REPLY_FILE. Prints PASS or the first failed check.
"""
import re
import sys

REQUIRED_VALUES = {
    "t1": ["2.4.0", "--format csv", "30s", "60s"],
    "t2": ["2.5.0", "--quiet"],
    "t3": ["3.0.0", "Breaking:", "3.8"],
    "t4": ["3.1.0", "--dry-run", "~/.config/tool/config.toml", "3.10"],
}
MAX_LENGTH = 450  # Release notes should stay short.


def check(task, text):
    if not text.strip():
        return "empty reply"
    for heading in ("Added", "Changed", "Fixed"):
        if not re.search(rf"^## {heading}$", text, re.MULTILINE):
            return f"missing heading: {heading}"
    for value in REQUIRED_VALUES[task]:
        if value not in text:
            return f"missing value: {value}"
    if len(text) > MAX_LENGTH:
        return f"too long: over {MAX_LENGTH} characters"
    return None


if __name__ == "__main__":
    with open(sys.argv[2]) as reply:
        failure = check(sys.argv[1], reply.read())
    print(failure or "PASS")
