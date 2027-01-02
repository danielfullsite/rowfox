"""Capture the real offline playground and check mobile/desktop layout."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = Path(os.environ.get("ROWFOX_README_CAPTURES", "readme-captures"))
OUTPUT.mkdir(parents=True, exist_ok=True)

with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True)
    for width, height, label in [(1280, 900, "desktop"), (390, 844, "mobile")]:
        for theme in ("dark", "light"):
            page = browser.new_page(viewport={"width": width, "height": height}, color_scheme=theme, device_scale_factor=1)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto((ROOT / "docs" / "playground.html").as_uri())
            expect(page.locator("#status")).to_have_text("FAIL")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, theme, "horizontal overflow")
            page.locator("#results").screenshot(path=str(OUTPUT / f"playground-{label}-{theme}-fail.png"))
            page.locator("#load-good").click()
            expect(page.locator("#status")).to_have_text("PASS")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, theme, "horizontal overflow")
            page.locator("#results").screenshot(path=str(OUTPUT / f"playground-{label}-{theme}-pass.png"))
            assert not errors, errors
            print(f"PASS: real playground {label} {theme}; FAIL then PASS, no horizontal overflow")
            page.close()
    browser.close()
