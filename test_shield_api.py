import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from fastapi.testclient import TestClient
from shield_api import create_app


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
                self.assertEqual(call().status_code, 503)
            finally:
                release.set()
            self.assertEqual(first.result().json()["status"], "REVIEW")
            self.assertEqual(call().status_code, 200)

    def test_playground(self):
        with TestClient(create_app(lambda: None)) as c:
            page = c.get("/")
            self.assertEqual(page.status_code, 200)
            self.assertIn("text/html", page.headers["content-type"])
            self.assertIn("/v1/evaluate", page.text)
            self.assertNotIn("/", c.get("/openapi.json").json()["paths"])
