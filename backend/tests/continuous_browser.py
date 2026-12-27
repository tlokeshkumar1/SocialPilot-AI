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
                live=True,
            ),
        )
        try:
            from sqlalchemy.ext.asyncio import create_async_engine
            from test_polling import Fixture

            from app import db

            db.engine = create_async_engine("sqlite+aiosqlite:///" + tmp + "/mock.db")
            store.data["connection"] = "alpha"
            mock = Fixture().transport
            global server
            server = uvicorn.Server(
                uvicorn.Config(
                    dashboard(
                        Selective(store, mock, mock, live=True, continuous=True),
                        password,
                    ),
                    host="127.0.0.1",
                    port=18947,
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
            page.goto("http://127.0.0.1:18947")
            page.get_by_label("Owner password").fill(password)
            page.get_by_text("Sign in", exact=True).click()
            page.locator("select[name=mode]").select_option(label="Auto reply")
            option = page.locator("input[name=casual_replies]")
            assert not option.is_checked()
            option.check()
            start = page.get_by_text("Start continuous replies", exact=True)
            assert start.is_disabled()
            page.get_by_text("Saved casual replies · Off").wait_for()
            page.get_by_text("Save rule", exact=True).click()
            page.get_by_text("Pinned tester · Auto reply").wait_for()
            assert option.is_checked()
            page.get_by_text("Saved casual replies · On").wait_for()
            page.on("dialog", lambda dialog: dialog.accept())
            start.click()
            page.get_by_text("Polling · continuous · pinned tester only").wait_for()
            assert option.is_disabled() and option.is_checked()
            page.get_by_text("Emergency stop", exact=True).click()
            page.get_by_text("Stopped", exact=True).wait_for()
            print("Saved opt-in passed")
            browser.close()
    finally:
        if server:
            server.should_exit = True
        thread.join(5)
