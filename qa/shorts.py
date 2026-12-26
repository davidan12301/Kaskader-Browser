"""Play two synthetic WebM clips in a disposable Chromium session."""
import secrets
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

base = "http://127.0.0.1:8831"
with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    page = browser.new_page(viewport={"width": 390, "height": 844}, has_touch=True)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(base + "/register/")
    password = secrets.token_urlsafe(32)
    for field, value in (("username", "clips"), ("password1", password), ("password2", password)):
        page.fill("#id_" + field, value)
    page.click("form button")
    page.fill("#id_username", "clips")
    page.fill("#id_password", password)
    page.click("form button")
    page.wait_for_url(base + "/")
    page.goto(base + "/apps/shorts/")
    for name in ("first.webm", "second.webm"):
        page.set_input_files("#id_video", dict(name=name, mimeType="video/webm",
                                               buffer=Path("test.webm").read_bytes()))
        page.locator("form:has(#id_video) button").click()
    expect(page.locator(".clip-open")).to_have_count(2)
    page.locator(".clip-open").first.click()
    player = page.locator("#shorts-player video")
    expect(player).to_have_js_property("readyState", 4)
    expect(page.locator("#clip-title")).to_have_text("second.webm")
    expect(page.locator("#clip-back")).to_be_disabled()
    page.keyboard.press("ArrowDown")
    expect(page.locator("#clip-title")).to_have_text("first.webm")
    expect(page.locator("#clip-next")).to_be_disabled()
    page.click("#clip-back")
    page.check("#clip-auto")
    expect(page.locator("#clip-title")).to_have_text("first.webm", timeout=8000)
    page.keyboard.press("Escape")
    expect(player).to_be_hidden()
    expect(player).to_have_js_property("paused", True)
    assert not errors, errors
    browser.close()
