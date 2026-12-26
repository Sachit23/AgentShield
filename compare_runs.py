"""Compare Colab prediction files by query. No GPU required."""
from collections import Counter
import json
from pathlib import Path


def read(path):
    rows = json.loads(Path(path).read_text(encoding="utf8"))
    index = {r["query"]: r for r in rows}
    if len(index) != len(rows) or not rows:
        raise ValueError(f"Duplicate queries or empty file: {path}")
    return index


def compare(first, second):
    old, new = read(first), read(second)
    if old.keys() != new.keys():
        raise ValueError("Different queries in the two files")
    counts = Counter()
    for query, a in old.items():
        b = new[query]
        if a["expected"] != b["expected"] or a["category"] != b["category"]:
            raise ValueError(f"Changed labels for {query}")
        status = {(True, True): "kept", (True, False): "regressed",
                  (False, True): "fixed", (False, False): "still wrong"}[
                      a["exact_match"], b["exact_match"]]
        counts[status] += 1
        if status != "kept":
            print(f"[{status}] {query}")
            if not b["exact_match"]:
                print("Expected:", b["expected"], "\nV1:", a["response"], "\nV2:", b["response"])
    print(dict(counts))


if __name__ == "__main__":
    print("Fresh")
    compare("v1_fresh_results.json", "v2_fresh_results.json")
    print("Regression")
    compare("finetuned_results.json", "v2_regression_results.json")
