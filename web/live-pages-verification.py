"""Read-only public deployment smoke test; no production writes."""
from pathlib import Path
from urllib.request import urlopen, Request
import hashlib
from playwright.sync_api import sync_playwright, expect

BASE = "https://danielfullsite.github.io/rowfox/"
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/"live-captures"
OUT.mkdir(exist_ok=True)
for path in ["index.html","performance.html","performance-data.js","performance.js","wordmark-light.png","playground.html","workflow.html","swap/index.html","olympics/index.html"]:
    with urlopen(Request(BASE+path,headers={"User-Agent":"Rowfox-Live-Verification/1.0"}),timeout=35) as response:
        data=response.read()
        assert response.status==200, (path,response.status)
    assert data == (ROOT/"docs"/path).read_bytes(), (path,"public bytes differ from checkout")
    print("HTTP 200; exact bytes:",path,hashlib.sha256(data).hexdigest(),flush=True)

with sync_playwright() as p:
    for name in ("desktop","iphone"):
        engine=p.chromium if name=="desktop" else p.webkit
        browser=engine.launch()
        opts={"viewport":{"width":1365,"height":900},"device_scale_factor":1} if name=="desktop" else dict(p.devices["iPhone 15"])
        opts.pop("default_browser_type",None)
        for theme in ("dark","light"):
            page=browser.new_page(**opts,color_scheme=theme)
            errors=[]
            page.on("pageerror",lambda e: errors.append(str(e)))
            page.goto(BASE+"performance.html",wait_until="networkidle")
            expect(page.locator("#count")).to_have_text("14")
            expect(page.locator("#wins")).to_have_text("14/14")
            expect(page.locator("#three")).to_have_text("7/14")
            expect(page.locator("#scenario option")).to_have_count(15)
            for i in range(15):
                page.locator("#scenario").select_option(str(i))
                assert page.locator("#chart .bar-row").count()>=2
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),(name,theme,i)
            page.locator("#scenario").select_option("0")
            page.screenshot(path=str(OUT/f"pages-performance-{name}-{theme}.png"))
            page.locator("#profile").select_option("unique")
            expect(page.locator("#memory")).to_contain_text("MiB")
            assert not errors, errors
            page.goto(BASE+"playground.html",wait_until="networkidle")
            expect(page.locator("#status")).to_have_text("FAIL")
            page.locator("#results").scroll_into_view_if_needed()
            page.screenshot(path=str(OUT/f"pages-demo-{name}-{theme}.png"))
            page.locator("#load-good").click()
            expect(page.locator("#status")).to_have_text("PASS")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.goto(BASE+"workflow.html",wait_until="networkidle")
            expect(page.locator("#preview")).to_be_visible()
            assert page.locator("#preview").text_content().strip()
            page.goto(BASE+"swap/",wait_until="networkidle")
            expect(page.locator("#play")).to_be_visible()
            page.goto(BASE+"olympics/",wait_until="networkidle")
            expect(page.locator("#start")).to_be_visible()
            assert not errors, errors
            print("PASS: live interactive Pages",name,theme,flush=True)
            # Public GitHub view, not the native iOS app.
            page.goto("https://github.com/danielfullsite/rowfox#readme",wait_until="domcontentloaded",timeout=60000)
            article=page.locator("article.markdown-body").first
            expect(article).to_be_visible(timeout=30000)
            expect(article).to_contain_text("Catch wrong rows",timeout=30000)
            article.evaluate("(e)=>e.scrollIntoView({block:'start'})")
            page.wait_for_timeout(1200)
            page.screenshot(path=str(OUT/f"github-readme-{name}-{theme}.png"))
            print("PASS: actual GitHub README",name,theme,flush=True)
            page.close()
        browser.close()
