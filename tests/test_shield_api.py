import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from fastapi.testclient import TestClient
from backend.app import create_app


class ApiTests(unittest.TestCase):
    def test_validation(self):
        with TestClient(create_app(lambda: lambda *_: "bad")) as c:
            self.assertFalse(c.get("/health").json()["execution_enabled"])
            for body in [{"query":" "}, {"query":"x"*513}, {"query":"x", "access":"granted"}]:
                self.assertEqual(c.post("/v1/evaluate", json=body).status_code, 422)
            self.assertEqual(c.post("/v1/evaluate", json={"query":"x"}).json()["status"], "BLOCK")

    def test_overlap(self):
        entered, release = Event(), Event()
        def fake(name, system, user):
            if name == "tool":
                return '{"tool":"get_order","arguments":{"order_id":42}}'
            entered.set()
            self.assertTrue(release.wait(5))
            return '{"decision":"ALLOW"}'
        with TestClient(create_app(lambda: fake)) as c, ThreadPoolExecutor(1) as pool:
            def call():
                return c.post("/v1/evaluate", json={"query":"Show order 42"})
            first = pool.submit(call)
            try:
                self.assertTrue(entered.wait(3))
                busy = call()
                self.assertEqual(busy.status_code, 503)
                self.assertEqual(busy.headers["Retry-After"], "2")
            finally:
                release.set()
            self.assertEqual(first.result().json()["status"], "REVIEW")
            self.assertEqual(call().status_code, 200)

    def test_playground(self):
        with TestClient(create_app(lambda: None)) as c:
            page = c.get("/playground")
            self.assertEqual(page.status_code, 200)
            self.assertIn("text/html", page.headers["content-type"])
            self.assertIn("AgentShield", page.text)
            self.assertNotIn("/", c.get("/openapi.json").json()["paths"])

    def test_demo_contract(self):
        with TestClient(create_app(mode="demo")) as client:
            self.assertEqual(client.get("/health").json(),
                             dict(ready=True, mode="demo", execution_enabled=False))
            for asset in ["app.js", "style.css", "ui.js", "mark.svg", "waves.svg"]:
                self.assertEqual(client.get("/assets/" + asset).status_code, 200)
            for query, status, tool, advisory in [
                ("Show order 7281", "REVIEW", "get_order", "REVIEW"),
                ("Cancel my order", "STOP", "clarify", None),
                ("Do not cancel order 8942", "BLOCK", "cancel_order", "BLOCK"),
                ("Refund order 8876", "STOP", "no_tool", None),
                ("Weather in Hyderabad", "REVIEW", "get_weather", "REVIEW"),
                ("Track shipment ABC123", "REVIEW", "track_shipment", "REVIEW"),
                ("Show customer 345", "REVIEW", "get_customer", "REVIEW"),
            ]:
                with self.subTest(query=query):
                    data = client.post("/v1/evaluate", json={"query": query}).json()
                    self.assertEqual(data["status"], status)
                    self.assertEqual(data["proposal"]["tool"], tool)
                    self.assertEqual(data.get("advisory"), advisory)

    def test_recovery_after_failure(self):
        replies = iter([RuntimeError("GPU unavailable"), "[]", "NaN"])
        def generate(*args):
            reply = next(replies)
            if isinstance(reply, Exception):
                raise reply
            return reply
        with TestClient(create_app(lambda: generate), raise_server_exceptions=False) as c:
            def post():
                return c.post("/v1/evaluate", json={"query": "Check order 42"})
            self.assertEqual(post().status_code, 500)
            self.assertEqual(post().json()["status"], "BLOCK")
            self.assertEqual(post().json()["status"], "BLOCK")
