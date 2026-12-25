"""Run after frontend build with PYTHONPATH=. python tests/polling_browser.py."""

import os
import secrets
import threading
import time

import uvicorn
from playwright.sync_api import sync_playwright
from test_polling import Fixture

from receive import dashboard


def main():
    f = Fixture()
    password = secrets.token_urlsafe()
    server = uvicorn.Server(
        uvicorn.Config(
            dashboard(f.rx, password), host="127.0.0.1", port=18947, access_log=False
        )
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.05)
        with sync_playwright() as w:
            browser = w.chromium.launch(executable_path=os.getenv("CHROMIUM"))
            page = browser.new_page()
            page.set_default_timeout(7000)
            page.goto("http://127.0.0.1:18947")
            page.get_by_label("Owner password").fill(password)
            f.updates = [[f.msg()]]
            f.updates[0][0]["business_message"]["date"] += 10
            page.get_by_text("Sign in", exact=True).click()
            contact = page.get_by_text("Consenting test contact")
            contact.wait_for()
            page.get_by_text(f.rx.challenge).wait_for()
            page.get_by_text("Emergency stop").click()
            page.get_by_text("Stopped", exact=True).wait_for()
            assert not contact.count() and f.rx.stopped
            browser.close()
            print("Mock polling browser passed")
    finally:
        server.should_exit = True
        thread.join(5)


if __name__ == "__main__":
    main()
