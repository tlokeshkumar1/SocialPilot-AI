import os
import secrets
import subprocess
import sys
import time

from playwright.sync_api import expect, sync_playwright

password = secrets.token_urlsafe()
process = subprocess.Popen(
    [sys.executable, "rehearse.py"],
    env={**os.environ, "REHEARSAL_PASSWORD": password},
    stdout=subprocess.PIPE,
    text=True,
)
try:
    time.sleep(2)
    with sync_playwright() as driver:
        browser = driver.chromium.launch(
            executable_path=os.getenv("CHROMIUM"), args=["--no-sandbox"]
        )
        page = browser.new_page()
        page.set_default_timeout(6000)
        page.goto("http://127.0.0.1:18945")
        page.get_by_label("Owner password").fill(password)

        def click(name):
            page.get_by_text(name, exact=True).first.click()

        click("Sign in")
        click("Connections")
        page.get_by_label("Telegram test chat").fill("33")
        click("Check Telegram scope")
        expect(page.get_by_role("status")).to_contain_text("One draft-only")
        click("Inbox")
        expect(page.get_by_text("business:33", exact=True)).to_have_count(1)
        expect(page.get_by_text("business:44", exact=True)).to_have_count(0)
        expect(page.get_by_label("Reply", exact=True)).to_have_count(0)
        click("Generate mock draft")
        page.get_by_label("Reply", exact=True).fill(
            "Could you share the location and salary range?"
        )
        click("Approve dry run")
        expect(page.get_by_text("approved", exact=True)).to_be_visible()
        click("Emergency stop")
        expect(page.get_by_text("● Stopped", exact=False)).to_be_visible()
        browser.close()
finally:
    process.terminate()
    output, _ = process.communicate(timeout=10)
assert output.count("SIMULATED one approved reply") == 1
print(
    "PASS: one eligible synthetic event, excluded sender blocked, duplicate suppressed, no automatic draft, edit, one mock approval, emergency stop."
)
