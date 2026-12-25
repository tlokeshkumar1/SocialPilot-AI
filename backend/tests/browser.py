"""Run after npm run build. Uses an isolated loopback process and temporary DB."""

import asyncio
import os
import secrets
import subprocess
import tempfile
import time

from playwright.sync_api import expect, sync_playwright

with tempfile.TemporaryDirectory() as tmp:
    os.environ.update(
        DATABASE_URL="sqlite+aiosqlite:///" + tmp + "/test.db", LLM_PROVIDER="mock"
    )
    from app.main import app, lifespan, setup

    pw = secrets.token_urlsafe()

    async def init():
        async with lifespan(app):
            await setup(pw)

    asyncio.run(init())
    proc = subprocess.Popen(
        [
            "python",
            "-c",
            'from app.main import app;from fastapi.staticfiles import StaticFiles;app.mount("/",StaticFiles(directory="../frontend/dist",html=True));import uvicorn;uvicorn.run(app,port=18941,access_log=False)',
        ]
    )
    try:
        time.sleep(2)
        with sync_playwright() as w:
            b = w.chromium.launch(
                executable_path=os.getenv("CHROMIUM"), args=["--no-sandbox"]
            )
            page = b.new_page()
            page.set_default_timeout(4500)
            page.on("pageerror", lambda e: print(str(e)[:200]))
            page.goto("http://127.0.0.1:18941")

            def click(s):
                page.get_by_text(s, exact=True).first.click()

            page.get_by_label("Owner password").fill(pw)
            click("Sign in")
            click("Contacts")
            click("Save contact")
            expect(page.get_by_role("status")).to_be_visible()
            click("Overview")
            expect(page.get_by_role("heading", name="Overview")).to_be_visible()
            page.locator("textarea").fill("hiring")
            click("Simulate")
            expect(page.get_by_text("Simulation · draft")).to_be_visible()
            click("Approvals")
            click("Approve dry run")
            expect(page.get_by_text("No conversations here yet.")).to_be_visible()
            page.set_viewport_size({"width": 375, "height": 810})
            for name in [
                "Overview",
                "Rules",
                "Connections",
                "Activity",
                "Settings",
                "Inbox",
                "Contacts",
            ]:
                click(name)
                assert page.evaluate(
                    "document.documentElement.scrollWidth<=innerWidth"
                ), name
            click("Connections")
            click("Test mock reply")
            expect(page.get_by_role("status")).to_contain_text("Mock only")
            page.get_by_label("Telegram test chat").fill("123")
            click("Check Telegram scope")
            expect(page.get_by_role("status")).to_contain_text("Preflight blocked")
            click("Emergency stop")
            expect(page.get_by_text("● Stopped", exact=False)).to_be_visible()
            print("Browser workflow passed")
            b.close()
    finally:
        proc.terminate()
        proc.wait()
