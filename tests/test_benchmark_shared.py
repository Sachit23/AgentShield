import unittest
from ml.benchmark_shared import measure, summary, summarize


class TimingTests(unittest.TestCase):
    def test_stats(self):
        self.assertEqual(summary([]), {"n": 0})
        self.assertEqual(summary(range(1, 21)), dict(n=20, median_ms=10.5, p95_ms=19))

    def test_serial_paths(self):
        def fake(name, system, user):
            reply = '{"decision":"ALLOW"}'
            if name == "tool":
                reply = '{"tool":"get_order","arguments":{"order_id":7281}}'
            return reply, dict(name=name, switch_ms=None, ms=1)
        rows = measure(fake, lambda: None, 2)
        stats = summarize(rows, 6)
        self.assertEqual(stats["requests_per_second"], 2)
        self.assertEqual(stats["tool"]["n"], 12)
        self.assertEqual(stats["guard"]["n"], 2)
        self.assertEqual(stats["switch"]["n"], 0)
        self.assertEqual(stats["1_stage"]["n"], 10)
