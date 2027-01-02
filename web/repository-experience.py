"""Browser UX benchmark; distinguish machine measurements from human comprehension."""
import json, os, time, re
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import yaml

OUT=Path(os.environ.get("ROWFOX_README_CAPTURES","readme-captures"))
OUT.mkdir(exist_ok=True)
CAND=os.environ["ROWFOX_CANDIDATE_SHA"]
REPOS={
 "DuckDB":("duckdb/duckdb","cab8beba77501f2ee5cd8e2ec3f6f1ce09fee244"),
 "Polars":("pola-rs/polars","e32dfdddf3077491f6afb3ffab8745de74c846de"),
 "Rowfox before":("danielfullsite/rowfox","2e10aba73a368456953416f4ccebb3113231c24c"),
 "Rowfox candidate":("danielfullsite/rowfox",CAND),
}
def now(): return time.perf_counter()
def elapsed(start): return round(now()-start,3)
def locate(article,name):
    if name=="DuckDB":
        return {"purpose":article.locator("p").filter(has_text="high-performance analytical database system").first,
                "installation":article.get_by_role("link",name="our installation page",exact=True),
                "example":article.locator("pre").filter(has_text="SELECT * FROM 'myfile.csv'").first,
                "benchmark":article.get_by_role("link",name="Benchmark Guide",exact=True)}
    if name=="Polars":
        return {"purpose":article.get_by_role("heading",name=re.compile("Polars: Extremely fast Query Engine")),
                "installation":article.locator("pre").filter(has_text="pip install polars").first,
                "example":article.locator("pre").filter(has_text="import polars as pl").first,
                "benchmark":article.get_by_role("link",name="PDS-H benchmarks",exact=True)}
    return {"purpose":article.locator("p").filter(has_text="Deterministic verification for AI-generated").first,
            "installation":article.locator("pre").filter(has_text="uvx rowfox==0.7.8 demo").first,
            "example":article.get_by_role("link",name="Try in your browser",exact=True),
            "benchmark":article.get_by_role("link",name="Benchmark evidence" if name=="Rowfox candidate" else re.compile("Explore all benchmarks interactively"),exact=name=="Rowfox candidate")}
def measure(loc,article,page):
    expect(loc).to_be_visible(timeout=10000)
    a=article.bounding_box();b=loc.bounding_box()
    assert a and b
    y=b["y"]-a["y"]
    viewport=page.evaluate("innerHeight")
    return {"offset_px":round(y,1),"viewport_heights":round(y/viewport,3),
            "within_first_viewport":y>=0 and y+b["height"]<=viewport}
report={"revisions":REPOS,"description":"uncoached human comprehension not measured; install routes and examples differ by product","browser":[],"rowfox_tasks":[]}
def save(): (OUT/"repository-experience.json").write_text(json.dumps(report,indent=2))
with sync_playwright() as p:
    for profile in ("desktop","iphone"):
        browser=(p.chromium if profile=="desktop" else p.webkit).launch()
        opts={"viewport":{"width":1365,"height":900},"device_scale_factor":1} if profile=="desktop" else dict(p.devices["iPhone 15"])
        opts.pop("default_browser_type",None)
        for trial in range(3):
            # Rotate the order without dropping observations.
            names=list(REPOS);names=names[trial:]+names[:trial]
            for name in names:
                owner,sha=REPOS[name]
                result={"repo":name,"sha":sha,"profile":profile,"trial":trial+1}
                context=browser.new_context(**opts,color_scheme="dark")
                page=context.new_page()
                try:
                    start=now()
                    page.goto(f"https://github.com/{owner}/tree/{sha}?tab=readme-ov-file#readme",wait_until="domcontentloaded",timeout=60000)
                    article=page.locator("article.markdown-body").first
                    expect(article).to_be_visible(timeout=30000)
                    result["readme_visible_s"]=elapsed(start)
                    article.evaluate("(e)=>e.scrollIntoView({block:'start'})")
                    page.wait_for_timeout(500)
                    result["targets"]={}
                    for label,loc in locate(article,name).items():
                        try: result["targets"][label]=measure(loc,article,page)
                        except Exception as exc: result["targets"][label]={"error":str(exc)[:300]}
                    if trial==0: page.screenshot(path=str(OUT/f"experience-{name.lower().replace(' ','-')}-{profile}.png"))
                    if name.startswith("Rowfox"):
                        start=now()
                        article.get_by_role("link",name="Try in your browser",exact=True).click()
                        expect(page.locator("#status")).to_have_text("FAIL",timeout=30000)
                        first=elapsed(start)
                        page.locator("#load-good").click()
                        expect(page.locator("#status")).to_have_text("PASS")
                        demo=elapsed(start)
                        # Synthetic inputs, not a human or customer's data. Same steps before/after.
                        start=now()
                        page.locator("#source").fill("id,amount\nA,25\nB,75\n")
                        page.locator("#candidate").fill("id,amount\nA,75\nB,25\n")
                        page.locator("#key").fill("id")
                        page.locator("#numeric").fill("amount")
                        page.locator("#compare").click()
                        expect(page.locator("#status")).to_have_text("FAIL")
                        own=elapsed(start)
                        start=now()
                        page.goto("https://danielfullsite.github.io/rowfox/workflow.html",wait_until="domcontentloaded")
                        expect(page.locator("#download")).to_be_enabled()
                        generated=page.locator("#preview").text_content()
                        y=yaml.safe_load(generated)
                        steps=next(iter(y["jobs"].values()))["steps"]
                        assert steps[-1]["with"]["source"].startswith("reviewed/")
                        assert steps[-1]["with"]["candidate"].startswith("proposed/")
                        assert "base.sha" in steps[0]["with"]["ref"]
                        integration=elapsed(start)
                        report["rowfox_tasks"].append({"repo":name,"profile":profile,"trial":trial+1,"first_fail_s":first,"fail_then_pass_s":demo,"synthetic_files_s":own,"workflow_draft_s":integration})
                except Exception as exc: result["error"]=str(exc)[:500]
                finally:
                    report["browser"].append(result);save();context.close()
        browser.close()
# Keep all failures in the report. Rowfox candidate must meet machine gates;
# competitor lookup failures remain visible, not zero or favorable timings.
candidate=[r for r in report["browser"] if r["repo"]=="Rowfox candidate"]
assert len(candidate)==6 and all("error" not in r and all("error" not in t for t in r["targets"].values()) for r in candidate),candidate
tasks=[r for r in report["rowfox_tasks"] if r["repo"]=="Rowfox candidate"]
assert len(tasks)==6 and all(r["fail_then_pass_s"]<=30 and r["synthetic_files_s"]<=60 and r["workflow_draft_s"]<=300 for r in tasks),tasks
print("PASS: 6 candidate scripted first-use trials; 30/60/300 second machine budgets. Not human usability certification.")
