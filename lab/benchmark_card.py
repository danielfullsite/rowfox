"""Compute simple baseline comparisons from the synthetic lab, then draw an honest SVG."""
import json
from pathlib import Path
p=Path(__file__).resolve().parent
d=json.loads((p/"results.json").read_text())
valid=[c for c in d["cases"] if c["expected"]=="FAIL"]
n=len(valid)
flagged=sum(c["observed"]=="FAIL" for c in valid)
baseline=sum(c["total_equal"] is False for c in valid)
assert n==7 and flagged==7 and baseline==1
report={"designed_valid_failure_scenarios":n,"reportrift_flagged":flagged,"grand_total_only_flagged":baseline,"missed_by_grand_total_only":n-baseline,"source_rows":d["source_rows"],"all_lab_controls":d["total"],"all_expected_statuses":d["passed"],"scope":"Synthetic, authored cases; grand-total-only baseline, not a competing product. No performance or production claim."}
(p/"benchmark.json").write_text(json.dumps(report,indent=2)+"\n")
ratio=flagged/baseline
svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="390" viewBox="0 0 1060 390">
<rect width="1060" height="390" rx="25" fill="#101424"/>
<rect x="1" y="1" width="1058" height="388" rx="24" fill="none" stroke="#353c58"/>
<g font-family="system-ui,Arial,sans-serif">
<rect x="32" y="34" width="34" height="34" rx="8" fill="#333a61"/>
<path d="M40 44h9m-9 8h9m-9 8h9m5-16h6m-6 8h6m-6 8h6" stroke="#bfb4ff" stroke-width="2"/>
<text x="80" y="58" fill="#f4f6fb" font-size="24" font-weight="700">ReportRift</text>
<text x="33" y="194" fill="#bfb4ff" font-size="120" font-weight="700">{ratio:.0f}×</text>
<text x="34" y="234" fill="#f4f6fb" font-size="25" font-weight="650">as many failures flagged</text>
<text x="34" y="267" fill="#aeb7d7" font-size="17">vs. a grand-total-only check</text>
<text x="34" y="298" fill="#aeb7d7" font-size="17">{n} designed failures · {d["source_rows"]:,} source rows</text>
<line x1="390" y1="28" x2="390" y2="335" stroke="#353c58" stroke-width="1"/>
<text x="423" y="58" font-size="17" fill="#aeb7d7">VALID FAILURE CASES FLAGGED</text>
<rect x="423" y="93" width="600" height="87" rx="12" fill="#1e2742"/>
<text x="445" y="124" fill="#fff" font-size="21" font-weight="700">ReportRift</text>
<rect x="610" y="139" width="320" height="17" rx="8" fill="#bfb4ff"/>
<text x="1005" y="153" text-anchor="end" fill="#f4f6fb" font-size="20" font-weight="700">{flagged}/{n}</text>
<rect x="423" y="194" width="600" height="87" rx="12" fill="#1a2239"/>
<text x="445" y="225" fill="#fff" font-size="21" font-weight="700">Grand total only</text>
<rect x="610" y="240" width="{320*baseline/n:.1f}" height="17" rx="8" fill="#8190ac"/>
<text x="1005" y="255" text-anchor="end" fill="#aeb7d7" font-size="20" font-weight="700">{baseline}/{n}</text>
<text x="423" y="321" font-size="16" fill="#aeb7d7">{d["passed"]}/{d["total"]} controls matched expected statuses (including invalid inputs).</text>
<rect x="21" y="348" width="1018" height="28" rx="8" fill="#242a43"/>
<text x="530" y="367" text-anchor="middle" font-size="14" fill="#bfc6dd">Authored synthetic test cases. This is not a competitor benchmark or general accuracy claim.</text>
</g></svg>'''
(p.parent/"assets"/"benchmark.svg").write_text(svg)
print(json.dumps(report,indent=2))
