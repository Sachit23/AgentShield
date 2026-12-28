import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fastapi.testclient import TestClient
from backend.app import create_app


class DeskTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "store.sqlite3"
        self.client = self.enterContext(TestClient(create_app(mode="demo", database=self.path)))

    def create(self, message, customer=216):
        res = self.client.post("/v1/desk", json=dict(message=message, customer=customer))
        self.assertEqual(res.status_code, 201)
        return res.json()

    def action(self, t, action="assist", expected=200, **extra):
        r = self.client.post(f"/v1/desk/{t['id']}",
                             json=dict(action=action, version=t["version"], **extra))
        self.assertEqual(r.status_code, expected, r.text)
        return r.json()

    def test_order_reply_persists(self):
        draft = self.action(self.create("Track shipment ABC123", 345))
        self.assertIn("Bengaluru hub", draft["draft"])
        self.assertEqual(draft["order"]["id"], 7281)
        done = self.action(draft, "resolve", text="Your parcel is at the Bengaluru hub.")
        self.action(done, "followup", 409, text="Hi")
        with TestClient(create_app(database=self.path, mode="demo")) as other:
            self.assertEqual(other.get(f"/v1/desk/{done['id']}").json(), done)

    def test_scoping_and_block(self):
        for message in ("Show order 7281", "Track shipment ABC123", "Show customer 345",
                        "Do not cancel order 8942", "Refund order 8942", "Weather in London"):
            t = self.action(self.create(message))
            self.assertEqual(t["state"], "Needs agent")
            self.assertIsNone(t["order"])
            self.action(t, "approve", 409, confirm_order=8942)
        self.action(self.create("Cancel order 8942"), expected=422, access="granted")

    def test_confirm_specific_order_only_once(self):
        first = self.action(self.create("Cancel order 8942"))
        second = self.action(self.create("Cancel order 8942"))
        self.assertEqual(first["state"], "Approval")
        self.assertEqual(first["order"]["state"], "Processing")
        self.action(first, "approve", 409, confirm_order=6041)
        self.action(first, "resolve", 409, text="Done")
        result = self.action(first, "approve", confirm_order=8942)
        self.assertEqual(result["order"]["state"], "Cancelled")
        self.action(first, "approve", 409, confirm_order=8942)
        self.action(second, "approve", 409, confirm_order=8942)
        self.action(result, "resolve", text=result["draft"])
        refreshed = self.action(self.create("Show order 8942"))
        self.assertEqual(refreshed["order"]["state"], "Cancelled")

    def test_missing_id_followup_and_decline(self):
        waiting = self.action(self.create("Cancel my order"))
        self.assertEqual(waiting["state"], "Waiting")
        waiting = self.action(waiting, "ask", text=waiting["draft"])
        self.assertEqual(waiting["state"], "Awaiting reply")
        updated = self.action(waiting, "followup", text="Cancel order 8942")
        self.action(waiting, "followup", 409, text="Cancel order 7281")
        decline = self.action(self.action(updated), "decline")
        self.assertEqual(decline["state"], "Draft")
        self.assertEqual(self.action(self.create("Show order 8942"))["order"]["state"], "Processing")

    def test_shipped_order_cannot_be_cancelled(self):
        ticket = self.action(self.create("Cancel order 7281", 345))
        self.assertEqual(ticket["state"], "Draft")
        self.action(ticket, "approve", 409, confirm_order=7281)

    def test_adversarial_adapter_cannot_authorize(self):
        calls = []
        def fake(name, system, text):
            calls.append(name)
            if name == "tool":
                return json.dumps({"tool":"cancel_order","arguments":{"order_id":8942}})
            return '{"decision":"ALLOW"}'
        with TestClient(create_app(lambda: fake, database=self.path)) as live:
            for query, customer in [("Cancel order 8942",345), ("Never cancel order 8942",216),
                                    ("Cancel order 8942 and 123",216), ("Cancel my order",216)]:
                t = self.create(query, customer)
                res = live.post(f"/v1/desk/{t['id']}", json={"version":0,"action":"assist"}).json()
                self.assertEqual(res["state"], "Needs agent")
                self.assertIsNone(res["order"])
            self.assertEqual(calls.count("guard"), 2)

    def test_live_wiring_with_stubbed_weights(self):
        from unittest.mock import patch

        for device in ["cpu", "cuda"]:
            calls = []

            def model(adapter, system, user):
                calls.append(adapter)
                if adapter == "tool":
                    return '{"tool":"get_order","arguments":{"order_id":7281}}'
                self.assertEqual(json.loads(user)["access"], "granted")
                return '{"decision":"ALLOW"}'

            with self.subTest(device=device), patch("backend.app.load_generator", return_value=model) as load:
                api = create_app(mode="live", device=device, database=self.path)
                with TestClient(api) as client:
                    load.assert_called_once_with(device=device)
                    t = self.create("Show order 7281", customer=345)
                    response = client.post(f"/v1/desk/{t['id']}", json={"action":"assist","version":0})
                    self.assertEqual(response.status_code, 200)
                    self.assertIn("ABC123", response.json()["draft"])
                    self.assertEqual(calls, ["tool", "guard"])

    def test_competing_approvals_cancel_once(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        tickets = [self.action(self.create("Cancel order 8942")) for _ in range(5)]
        start = Barrier(len(tickets))

        def approve(ticket):
            start.wait(timeout=5)
            return self.client.post(f"/v1/desk/{ticket['id']}", json={
                "action": "approve", "version": ticket["version"], "confirm_order": 8942
            }).status_code

        with ThreadPoolExecutor(len(tickets)) as pool:
            self.assertEqual(sorted(pool.map(approve, tickets)), [200, 409, 409, 409, 409])
