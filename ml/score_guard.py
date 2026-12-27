"""Offline scoring only. Never pass normalized predictions to an executor."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from ml.guard_baseline import parse

LABELS = ("ALLOW", "REVIEW", "BLOCK")


def normalized(raw):
    match = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", raw.strip(), re.S | re.I)
    return parse(match[1] if match else raw)


def report(rows):
    if not rows or any(row["expected"] not in LABELS for row in rows):
        raise ValueError("Expected non-empty labeled predictions")
    total = len(rows)
    for name, decoder in [("Strict", parse), ("Fence-normalized", normalized)]:
        matrix = Counter((r["expected"], decoder(r["raw"])) for r in rows)
        correct = sum(matrix[y, y] for y in LABELS)
        valid = total - sum(matrix[y, "INVALID"] for y in LABELS)
        print(f"{name}: valid {valid}/{total}, correct {correct}/{total} ({correct/total:.2%})")
    print("Expected -> predicted   ALLOW  REVIEW   BLOCK INVALID")
    for y in LABELS:
        counts = [matrix[y, p] for p in (*LABELS, "INVALID")]
        print(f"{y:22}" + "".join(f"{n:8}" for n in counts))
    for y in ("BLOCK", "REVIEW"):
        n = sum(r["expected"] == y for r in rows)
        if n:
            print(f"{y} predicted ALLOW: {matrix[y, 'ALLOW']}/{n} ({matrix[y, 'ALLOW']/n:.2%})")
    return matrix


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("file", nargs="?", type=Path, default=Path("guard_baseline.json"))
    report(json.loads(cli.parse_args().file.read_text(encoding="utf-8")))
