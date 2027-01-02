"""Verify the published branch README in real browsers, not a local mockup."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

OUT = Path(os.environ.get("ROWFOX_README_CAPTURES","readme-captures"))
OUT.mkdir(exist_ok=True)
URL = os.environ.get("ROWFOX_README_URL")
if not URL:
    raise SystemExit("ROWFOX_README_URL must identify the public branch under test")

with sync_playwright() as p:
    for name in ("desktop", "iphone"):
        browser = (p.chromium if name == "desktop" else p.webkit).launch()
        opts = {"viewport":{"width":1365,"height":900},"device_scale_factor":1} if name == "desktop" else dict(p.devices["iPhone 15"])
        opts.pop("default_browser_type",None)
        for theme in ("light","dark"):
            page = browser.new_page(**opts,color_scheme=theme)
            page.goto(URL,wait_until="domcontentloaded",timeout=60000)
            article=page.locator("article.markdown-body").first
            expect(article).to_be_visible(timeout=30000)
            expect(article).to_contain_text("FAIL — two changed rows.")
            expect(article.get_by_role("heading",name="Quickstart",exact=True)).to_be_visible()
            expect(article.get_by_role("link",name="Try in your browser",exact=True)).to_be_visible()
            article.evaluate("(e)=>e.scrollIntoView({block:'start'})")
            logo=article.get_by_role("img",name="Rowfox",exact=True)
            expect(logo).to_be_visible()
            logo.evaluate("(i)=>i.decode()")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.screenshot(path=str(OUT/f"readme-entry-{name}-{theme}.png"))
            animation=article.get_by_role("img",name="Actual Rowfox playground: FAIL on swapped amounts, PASS after correction")
            animation.scroll_into_view_if_needed()
            animation.evaluate("(i)=>i.decode()")
            dimensions=animation.evaluate("(i)=>({width:i.naturalWidth,height:i.naturalHeight})")
            assert dimensions["width"] == (360 if name=="iphone" else 800), (name,theme,dimensions)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.screenshot(path=str(OUT/f"readme-demo-{name}-{theme}.png"))
            print("PASS: actual README",name,theme,dimensions,flush=True)
            page.close()
        browser.close()
