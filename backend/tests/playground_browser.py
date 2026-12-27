"""Run with PYTHONPATH=. after the dashboard build. No external transports."""

import os
import secrets
import tempfile
import threading
import time

import uvicorn
from playwright.sync_api import sync_playwright

from playground import Lab
from receive import dashboard

with tempfile.TemporaryDirectory() as tmp:
    password = secrets.token_urlsafe()

    def serve():
        global server
        server = uvicorn.Server(
            uvicorn.Config(
                dashboard(Lab(), password),
                host="127.0.0.1",
                port=18949,
                access_log=False,
            )
        )
        server.run()

    server = None
    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server and server.started:
                break
            time.sleep(0.05)
        assert server and server.started
        with sync_playwright() as w:
            browser = w.chromium.launch(executable_path=os.getenv("CHROMIUM"))
            page = browser.new_page()
            page.set_default_timeout(8000)
            page.goto("http://127.0.0.1:18949")
            page.get_by_label("Owner password").fill(password)
            page.get_by_text("Sign in", exact=True).click()
            page.get_by_label("Message", exact=True).fill("em chesthunav")

            def click(text):
                page.get_by_text(text, exact=True).click()

            click("Review request")
            click("Cancel")
            click("Review request")
            click("Run simulation")
            page.get_by_text("Nee message ki reply isthunna.", exact=True).wait_for()
            click("Use last exchange as context")
            assert "Nee message" in page.get_by_label("Optional context").input_value()
            click("Clear")
            assert not page.get_by_label("Optional context").input_value()
            page.get_by_label("Message", exact=True).fill("claim your prize")
            click("Review request")
            click("Run simulation")
            page.get_by_text("QUALITY_CHECK_FAILED", exact=False).wait_for()
            click("End session")
            page.get_by_label("Owner password").wait_for()
            browser.close()
            print("Playground browser passed")
    finally:
        if server:
            server.should_exit = True
        thread.join(5)
