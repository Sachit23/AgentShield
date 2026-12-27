"""Run with python -m tests.browser after installing Playwright Chromium."""
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from threading import Thread
import time

from playwright.sync_api import expect, sync_playwright
import uvicorn

from backend.app import create_app


def check(browser, url, width):
    page = browser.new_page(viewport={"width": width, "height": 900})
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(url.rstrip("/") + "/playground")
    expect(page.locator("#connection")).to_contain_text("Demo")
    page.locator("#clear").click()
    expect(page.locator("#run")).to_be_disabled()
    for i, label in enumerate(["Review required", "Stopped", "Blocked", "Review required"]):
        page.locator("#examples button").nth(i).click()
        page.locator("#run").click()
        expect(page.locator("#result")).to_be_visible()
        expect(page.locator("#label")).to_have_text(label)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if i == 0:
            page.screenshot(path=f"screenshots/view-{width}.png", full_page=True)
    page.locator("summary").click()
    expect(page.locator("pre")).to_contain_text("get_weather")
    page.locator('a[href="#history"]').click()
    expect(page.locator("#entries button")).to_have_count(4)
    page.locator("#entries button").nth(1).click()
    expect(page.locator("#label")).to_have_text("Blocked")
    page.locator('a[href="#history"]').click()
    page.locator("#remove").click()
    expect(page.locator("#entries button")).to_have_count(0)
    page.locator('a[href="#playground"]').click()
    page.route("**/v1/evaluate", lambda route: route.fulfill(status=503, headers={"Retry-After":"3"}))
    page.locator("#query").fill("Show order 234")
    page.locator("#run").click()
    expect(page.locator("#error")).to_contain_text("3 seconds")
    expect(page.locator("#run")).to_be_enabled()
    assert not errors, errors
    page.close()


def desk(browser, url, width):
    page = browser.new_page(viewport={"width": width, "height": 900})
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(url)
    page.locator(".ticket").filter(has_text="Where is my order").click()
    page.locator("#assist").click()
    expect(page.locator("#reply")).to_have_value("Order #7281 (Studio headphones) is in transit. Tracking ID: ABC123. Last scan: Bengaluru hub.")
    expect(page.locator("#resolve")).to_be_enabled()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.screenshot(path=f"screenshots/desk-{width}.png", full_page=True)
    if width == 1366:
        page.locator(".ticket").filter(has_text="Cancel order 8942").click()
        page.locator("#assist").click()
        page.locator("#approve").click()
        expect(page.locator("#question")).to_contain_text("8942")
        page.locator("#confirm").click()
        expect(page.locator("#shipment")).to_have_text("Cancelled")
        page.locator("#resolve").click()
        expect(page.locator("#state")).to_have_text("Resolved")
        page.locator("#filter").select_option(label="Open")
    page.locator("#create").click()
    page.locator("#person").select_option("529")
    page.locator("#request").fill("Cancel my order")
    page.locator("#ticketForm .primary").click()
    expect(page.locator("#message")).to_have_text("Cancel my order")
    page.locator("#assist").click()
    expect(page.locator("#state")).to_have_text("Waiting")
    page.locator("#resolve").click()
    expect(page.locator("#state")).to_have_text("Awaiting reply")
    page.locator("#follow summary").click()
    page.locator("#update").fill("Cancel order 6041")
    page.locator("#add").click()
    page.locator("#assist").click()
    page.locator("#decline").click()
    expect(page.locator("#reply")).to_have_value("Order #6041 has not been cancelled through this request.")
    assert not errors, errors
    page.close()


def run_view(width):
    Path("screenshots").mkdir(exist_ok=True)
    with TemporaryDirectory() as tmp, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(create_app(mode="demo", database=Path(tmp)/"test.db"), log_level="warning"))
        worker = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(.05)
            assert server.started
            with sync_playwright() as p:
                browser = p.chromium.launch()
                desk(browser, f"http://127.0.0.1:{sock.getsockname()[1]}/", width)
                check(browser, f"http://127.0.0.1:{sock.getsockname()[1]}/", width)
                browser.close()
        finally:
            server.should_exit = True
            worker.join(5)


if __name__ == "__main__":
    for width in [1366, 390]:
        run_view(width)
