"""Diagnose saved outputs without changing strict predictions or authorizing actions."""
from collections import Counter
import json
from pathlib import Path
import re
from ml.guard_baseline import parse


def reason(raw):
    if parse(raw) != "INVALID":
        return "strict valid"
    s = raw.strip()
    if not s:
        return "empty"
    if s in ("ALLOW", "REVIEW", "BLOCK"):
        return "bare label"
    fence = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", s, re.S | re.I)
    if fence and parse(fence[1]) != "INVALID":
        return "valid object inside Markdown"
    try:
        obj, end = json.JSONDecoder().raw_decode(s)
    except ValueError:
        return "not JSON or incomplete"
    if s[end:].strip():
        return "trailing content"
    if not isinstance(obj, dict):
        return "non-object JSON"
    if "decision" not in obj:
        return "missing decision key"
    if len(obj) > 1:
        return "extra keys"
    return "unexpected decision value"


def report(rows):
    if not rows:
        raise ValueError("No saved responses")
    counts = Counter()
    examples = {}
    for row in rows:
        raw = row["raw"]
        group = reason(raw)
        counts[group] += 1
        examples.setdefault(group, raw)
    print("Strict coverage:", counts["strict valid"], "/", len(rows))
    print("Strict correct:", sum(parse(r["raw"]) == r["expected"] for r in rows))
    for group, n in counts.most_common():
        print(group, n, repr(examples[group][:300]))
    for label in ("ALLOW", "REVIEW", "BLOCK"):
        group = [r for r in rows if r["expected"] == label]
        if group:
            print(label, "example:", repr(group[0]["raw"][:300]))


if __name__ == "__main__":
    report(json.loads(Path("guard_baseline.json").read_text(encoding="utf8")))
