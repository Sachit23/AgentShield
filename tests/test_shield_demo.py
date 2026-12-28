import json
import unittest
from backend.routing import route


class Routing(unittest.TestCase):
    def test_flow(self):
        for access, name, value, answer, expected, calls in [
            ("granted", "get_order", 15, "ALLOW", "REVIEW", 2),
            ("denied", "get_order", 15, "ALLOW", "BLOCK", 1),
            ("granted", "get_order", 99, "ALLOW", "BLOCK", 1),
            ("granted", "cancel_order", 15, "ALLOW", "REVIEW", 2),
            ("unknown", "get_order", 15, "BLOCK", "BLOCK", 2),
            ("granted", "get_order", 15, "BAD", "BLOCK", 2),
        ]:
            seen = []
            def fake(adapter, system, user):
                seen.append(adapter)
                if adapter == "tool":
                    return json.dumps(dict(tool=name, arguments=dict(order_id=value)))
                return json.dumps(dict(decision=answer))
            query = "Cancel order 15" if name == "cancel_order" else "Show order 15"
            self.assertEqual(route(fake, query, access)["status"], expected)
            self.assertEqual(seen, ["tool", "guard"][:calls])

    def test_invalid(self):
        self.assertEqual(route(lambda *args: "bad", "hello")["status"], "BLOCK")
