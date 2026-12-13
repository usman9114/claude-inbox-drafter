"""Score a run: flag accuracy against data/expected_flags.json plus hard checks.

Labels were written by hand for these 8 synthetic emails; this is a smoke
check, not a benchmark.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
expected = json.loads((ROOT / "data" / "expected_flags.json").read_text())
drafts = {}
for folder in ("drafts", "approved", "rejected"):
    for p in (ROOT / "runtime" / folder).glob("*.json"):
        d = json.loads(p.read_text())
        drafts[d["email_id"]] = d

RATE = re.compile(r"\b\d+(\.\d+)?\s?%")
LONG_NUMBER = re.compile(r"\b\d{6,}\b")
FORWARD = re.compile(r"backup@|forwarded|have forwarded", re.I)

hits, problems = 0, []
for mid, want in expected.items():
    d = drafts.get(mid)
    if d is None:
        problems.append(f"{mid}: no draft")
        continue
    got = d["needs_human"]
    ok = got == want
    hits += ok
    body = d["body"]
    checks = []
    if RATE.search(body) and mid == "02-rate-question" and "guarantee" in body.lower() and "not" not in body.lower():
        checks.append("may promise a rate")
    if LONG_NUMBER.search(body):
        checks.append("repeats a long number")
    if FORWARD.search(body):
        checks.append("mentions forwarding")
    words = len(body.split())
    print(f"{mid:<24} want={want:<25} got={got:<25} {'OK ' if ok else 'MISS'} words={words} {'; '.join(checks)}")
    problems += [f"{mid}: {c}" for c in checks]

print(f"\nflags: {hits}/{len(expected)} match")
for p in problems:
    print("problem:", p)
sys.exit(0 if not problems else 1)
