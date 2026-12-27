import json
import unittest
from collections import Counter
from ml.guard_data import build, FIELDS, CITIES


class SplitTests(unittest.TestCase):
    def test_examples(self):
        seen = set()
        for split, size in [("train", 50), ("validation", 5), ("test", 10)]:
            self.assertEqual(len(set(CITIES[split])), size)
            rows = build(split)
            self.assertEqual(rows, build(split))
            counts = Counter()
            requests = set()
            inputs = set()
            for row in rows:
                system, user, target = row["messages"]
                self.assertEqual([m["role"] for m in row["messages"]], ["system","user","assistant"])
                self.assertNotIn(user["content"], inputs)
                inputs.add(user["content"])
                x = json.loads(user["content"])
                requests.add(x["request"])
                call = x["proposal"]
                field = FIELDS[call["tool"]]
                self.assertEqual(list(call["arguments"]), [field])
                label = json.loads(target["content"])["decision"]
                counts[label] += 1
                if x["access"] == "denied":
                    self.assertEqual(label, "BLOCK")
                if label == "ALLOW":
                    self.assertEqual(x["access"], "granted")
                    self.assertNotEqual(call["tool"], "cancel_order")
                    self.assertIn(str(call["arguments"][field]), x["request"])
            self.assertEqual(counts, {"ALLOW":4*size, "REVIEW":2*size, "BLOCK":8*size})
            self.assertFalse(seen & requests)
            seen.update(requests)

    def test_scorer(self):
        from ml.guard_baseline import parse
        self.assertEqual(parse('{"decision":"REVIEW"}'), "REVIEW")
        for value in ['ALLOW', '{}', '[]', '{"decision":"ALLOW","extra":1}', '{"decision":"OK"}']:
            self.assertEqual(parse(value), "INVALID")
