"""Export branded artwork with Inkscape, Inter and DM Mono. Never relabel stale data."""
import json
import subprocess
from pathlib import Path

lab = Path(__file__).resolve().parent
assets = lab.parent / "assets"
def read(name):
    return json.loads((lab / (name + "_results.json")).read_text(encoding="utf8"))

def main():
    benchmark = read("real_world")
    assert benchmark["versions"]["reportrift"] == "0.4.0"
    assert benchmark["dataset"]["source_rows"] == 1461
    for name, errors in [("reportrift", []), ("pandas_diy", []), ("csv_diff", [4,13,14,17,18])]:
        cases = benchmark["cases"]
        assert len(cases)==18 and [i for i,c in enumerate(cases,1)
            if (c[name]=="PASS") != (c["expected"]=="PASS")] == errors
    edits=read("authorized_changes")["cases"]
    assert len(edits)==7 and all(c["expected"] == c["reviewed_delivery"] for c in edits)
    assert sum(c["expected"]=="PASS" for c in edits)==1
    proofs=read("markitdown")
    assert proofs["versions"]["markitdown"]=="0.1.10"
    assert len(proofs["cases"])==2 and all(c["actual"]["status"]=="FAIL" and
        c["faithful_control"]["status"]=="PASS" for c in proofs["cases"])
    for name in ("hero","hero-dark","real-benchmark","approved-change","markitdown-proof"):
        subprocess.run(["inkscape", str(assets/(name+".svg")), "-o", str(assets/(name+".png"))], check=True)

if __name__=="__main__":
    main()
