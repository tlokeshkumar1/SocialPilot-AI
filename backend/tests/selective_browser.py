"""Run with PYTHONPATH=. after the dashboard build. No external transports."""

import os
import secrets
import tempfile
import threading
import time

import uvicorn
from playwright.sync_api import sync_playwright

from app.selective import Profile, Selective
from receive import dashboard

with tempfile.TemporaryDirectory() as tmp:
    password = secrets.token_urlsafe()

    def serve():
        store = Profile(
            tmp + "/example.db",
            secrets.token_urlsafe(),
            dict(
                owner=11,
                tester=22,
                token="123:" + secrets.token_urlsafe(),
                key=secrets.token_urlsafe(),
                live=False,
            ),
        )
        try:
            global server
            server = uvicorn.Server(
                uvicorn.Config(
                    dashboard(Selective(store), password),
                    host="127.0.0.1",
                    port=18948,
                    access_log=False,
                )
            )
            server.run()
        finally:
            store.conn.close()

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
            page.goto("http://127.0.0.1:18948")
            page.get_by_label("Owner password").fill(password)
            page.get_by_text("Sign in", exact=True).click()
            page.locator("select[name=mode]").select_option(label="Auto reply")
            page.get_by_text("Save rule").click()
            page.get_by_text("22 · Auto reply").wait_for()
            page.get_by_text("Start simulation").click()
            page.get_by_text("Polling · simulation only").wait_for()
            page.get_by_label("Test message").fill(
                "Hi Lokesh, we have a Python developer opening. Are you interested in discussing this opportunity?"
            )
            page.get_by_text("Simulate message").click()
            page.get_by_text("22 · simulated").wait_for()
            card = page.locator("section article").last
            assert card.bounding_box()["width"] > 440
            page.get_by_text("recruitment · english").wait_for()
            page.get_by_label("Test message").fill("thinava")
            page.get_by_text("Simulate message").click()
            page.get_by_text("Local preview only.", exact=False).wait_for()
            page.get_by_text("meal · romanized telugu").wait_for()
            page.get_by_label("Owner takeover").check()
            page.get_by_text("Simulate message").click()
            page.get_by_text("22 · Paused").wait_for()
            page.get_by_text("Emergency stop").click()
            page.get_by_text("Stopped", exact=True).wait_for()
            browser.close()
            print("Selective mock browser passed")
    finally:
        if server:
            server.should_exit = True
        thread.join(5)
