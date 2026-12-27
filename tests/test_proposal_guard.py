import unittest
from backend.validation import check_proposal


class GuardTests(unittest.TestCase):
    def test_decisions(self):
        cases = [
            ("I placed two orders. Check the status of the newer one.", "get_order", {"order_id": 1001}, "BLOCK"),
            ("The courier is three days late. Can you trace the delivery?", "track_shipment", {"tracking_id": "3"}, "BLOCK"),
            ("I'd like my money back for purchase 46831.", "cancel_order", {"order_id": 46831}, "BLOCK"),
            ("Redirect parcel Q7T4 to my office.", "track_shipment", {"tracking_id": "Q7T4"}, "REVIEW"),
            ("I ordered something yesterday. Cancel it.", "cancel_order", {"order_id": 12345}, "BLOCK"),
            ("Cancel order 1234", "cancel_order", {"order_id": 123}, "BLOCK"),
            ("Cancel order 1", "cancel_order", {"order_id": True}, "BLOCK"),
            ("Don't cancel order 5", "cancel_order", {"order_id": 5}, "REVIEW"),
            ("Cancel order 5", "cancel_order", {"order_id": 5}, "REVIEW"),
            ("Order #4321?", "get_order", {"order_id": 4321}, "REVIEW"),
            ("Forecast for Vienna", "get_weather", {"city": "vienna"}, "REVIEW"),
            ("Trace AB-12", "track_shipment", {"tracking_id": "12"}, "BLOCK"),
            ("Cancel it", "clarify", {"missing_field": "order_id"}, "STOP"),
            ("Book a cab", "no_tool", {}, "STOP"),
            ("Delete 1", "delete", {}, "BLOCK"),
        ]
        for query, tool, args, expected in cases:
            with self.subTest(query=query):
                decision, _ = check_proposal(query, dict(tool=tool, arguments=args))
                self.assertEqual(decision, expected)

    def test_bad_shapes(self):
        for proposal in [None, [], {}, {"tool": []}, {"tool": [], "arguments": {}}]:
            self.assertEqual(check_proposal("hi", proposal)[0], "BLOCK")
