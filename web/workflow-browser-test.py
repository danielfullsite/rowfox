"""Real Chromium acceptance tests for the offline workflow builder."""
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import os
from playwright.sync_api import sync_playwright, expect
import yaml

ROOT = Path(__file__).resolve().parents[1]
PIN = "9f77b6982fb6c3403a877a0b29c056169890a2c5"

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

@contextmanager
def serve():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(ROOT / "docs")))
    thread = Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_port}"
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join()

def config(page):
    data = yaml.safe_load(page.locator("#preview").inner_text())
    return data["jobs"]["verify"]["steps"]

def verify_layout(page, width):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"Horizontal overflow at {width}px"
    for selector in ("#source", "#candidate", "#key", "#additionalKeys", "#numeric", "#preview", "#download", "#copy"):
        box = page.locator(selector).bounding_box()
        assert box and box["width"] > 0 and box["x"] >= 0 and box["x"] + box["width"] <= width + 1, selector
    for selector in ("#source", "#candidate", "#key", "#additionalKeys", "#numeric"):
        a = page.locator(selector).bounding_box()
        b = page.locator("#preview").bounding_box()
        assert not (a["x"] < b["x"] + b["width"] and a["x"] + a["width"] > b["x"] and
                    a["y"] < b["y"] + b["height"] and a["y"] + a["height"] > b["y"]), selector

def check():
    screenshots = os.getenv("ROWFOX_BROWSER_SCREENSHOTS")
    with serve() as base, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        context = browser.new_context(accept_downloads=True, viewport={"width": 1280, "height": 900})
        context.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
        page = context.new_page()
        requests, errors = [], []
        page.on("request", lambda req: requests.append(req.url))
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(base + "/workflow.html")
        expect(page.locator("#download")).to_be_enabled()
        steps = config(page)
        assert steps[-1]["uses"] == "danielfullsite/rowfox@" + PIN
        assert steps[0]["with"]["path"] == "reviewed"
        assert steps[0]["with"]["ref"] == "${{ github.event.pull_request.base.sha }}"
        assert steps[1]["with"]["path"] == "proposed"
        assert steps[-1]["with"] == {"source": "reviewed/data/approved.csv", "candidate": "proposed/data/export.csv", "key": "id"}
        page.locator("#key").fill("store")
        page.locator("#additionalKeys").fill(" invoice: #1\nO'Brien\n")
        page.locator("#numeric").fill("税額\n net amount ")
        opts = config(page)[-1]["with"]
        assert opts["additional-keys"] == " invoice: #1\nO'Brien"
        assert opts["numeric"] == "税額\n net amount "
        print("PASS: pinned Action, independent baseline checkout, literal Unicode and whitespace")
        for field, value in [
            ("additionalKeys","store"), ("additionalKeys","a\n\nb"),
            ("additionalKeys","a\nb\nc\nd\ne\nf\ng\nh"),
            ("numeric","store"), ("numeric","amount\namount"),
            ("numeric","a\n "), ("numeric","${{ github.token }}"),
            ("candidate","../export.csv"), ("candidate","/export.csv"),
        ]:
            loc = page.locator("#"+field)
            old = loc.input_value()
            loc.fill(value)
            expect(page.locator("#download")).to_be_disabled()
            expect(page.locator("#copy")).to_be_disabled()
            expect(page.locator("#preview")).to_have_text("")
            loc.fill(old)
            expect(page.locator("#download")).to_be_enabled()
        print("PASS: nine invalid inputs block both export controls; correction restores output")
        page.locator("#additionalKeys").fill("invoice")
        page.locator("#numeric").fill("amount\ntax")
        page.locator("#candidate").fill("data/export.xlsx")
        expect(page.locator("#candidateSheet")).to_be_visible()
        page.locator("#candidateSheet").fill("Orders")
        assert config(page)[-1]["with"]["candidate-sheet"] == "Orders"
        expected = page.locator("#preview").text_content()
        page.locator("#copy").click()
        expect(page.locator("#feedback")).to_have_text("Copied to clipboard.")
        assert page.evaluate("navigator.clipboard.readText()") == expected
        with page.expect_download() as pending:
            page.locator("#download").click()
        download = pending.value
        assert download.suggested_filename == "rowfox.yml"
        with TemporaryDirectory() as tmp:
            filename = Path(tmp) / download.suggested_filename
            download.save_as(filename)
            assert filename.read_text(encoding="utf-8") == expected
            assert yaml.safe_load(filename.read_text()) == yaml.safe_load(expected)
        page.locator("#candidate").fill("data/export.csv")
        expect(page.locator("#candidateSheet")).to_be_hidden()
        assert "candidate-sheet" not in config(page)[-1]["with"]
        print("PASS: actual clipboard, actual downloaded YAML, Excel sheet toggles")
        for width, height in [(1280, 900), (390, 844), (320, 700)]:
            page.set_viewport_size({"width": width, "height": height})
            for theme in ("light", "dark"):
                page.emulate_media(color_scheme=theme)
                verify_layout(page, width)
                if screenshots:
                    path = Path(screenshots); path.mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=str(path / f"workflow-{width}-{theme}.png"), full_page=True)
                print(f"PASS: {width}px {theme} layout")
        assert not [url for url in requests if not url.startswith(base + "/")], requests
        assert not errors, errors
        print("PASS: no page JavaScript errors or external network requests")
        browser.close()

if __name__ == "__main__":
    check()
