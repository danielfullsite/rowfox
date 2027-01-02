"""Real Chromium and WebKit tests of the standalone evidence index."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ.get("ROWFOX_README_CAPTURES", "readme-captures"))
OUT.mkdir(exist_ok=True)
with sync_playwright() as p:
    for engine in ("chromium", "webkit"):
        browser = getattr(p, engine).launch()
        for mobile in (False, True):
            for theme in ("light", "dark"):
                opts = dict(p.devices["iPhone 15"]) if mobile and engine == "webkit" else {"viewport":{"width":390 if mobile else 1280,"height":844 if mobile else 900}}
                opts.pop("default_browser_type",None)
                page=browser.new_page(**opts, color_scheme=theme)
                errors=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.goto((ROOT/"docs"/"performance.html").as_uri())
                expect(page.locator("#count")).to_have_text("14")
                expect(page.locator("#wins")).to_have_text("14/14")
                expect(page.locator("#three")).to_have_text("7/14")
                expect(page.locator("#scenario option")).to_have_count(15)
                expect(page.locator("#all tr")).to_have_count(15)
                expect(page.locator("#chart .bar-row")).to_have_count(6)
                assert page.locator("#samples").text_content().count("runs") == 6
                assert page.locator("header img").evaluate("(img) => img.complete && img.naturalWidth > 0")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.evaluate("({width:innerWidth, scroll:document.documentElement.scrollWidth, selected:document.querySelector('#scenario').value, overflowing:[...document.querySelectorAll('*')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).map(e=>[e.tagName,e.id,e.className,e.getBoundingClientRect().right]).slice(0,20)})")
                # Inspect all scenarios, including the repeated control, and both sorting orders.
                for i in range(15):
                    page.locator("#scenario").select_option(str(i))
                    assert page.locator("#source").get_attribute("href").endswith("v0.7.8-wheel.json")
                    assert "Rowfox" in page.locator("#chart").text_content()
                    for order in ("name","fast"):
                        page.locator("#order").select_option(order)
                        assert page.locator("#chart .bar-row").count() >= 2
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.evaluate("({width:innerWidth, scroll:document.documentElement.scrollWidth, selected:document.querySelector('#scenario').value, overflowing:[...document.querySelectorAll('*')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).map(e=>[e.tagName,e.id,e.className,e.getBoundingClientRect().right]).slice(0,20)})")
                page.locator("details summary").first.click()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.locator("details summary").first.click()
                page.locator("#profile").select_option("unique")
                assert "competitive_speed_unique.json" in page.locator("#memory-source").get_attribute("href")
                page.locator("#profile").select_option("repeated")
                page.locator("#scenario").select_option("0")
                assert page.locator("#accuracy tr").count() >= 8
                expect(page.locator("#wheel tr")).to_have_count(3)
                assert not errors, errors
                page.screenshot(path=str(OUT/f"performance-{engine}-{'mobile' if mobile else 'desktop'}-{theme}.png"),full_page=True)
                page.close()
                print(f"PASS: {engine} {'mobile' if mobile else 'desktop'} {theme}")
        browser.close()
