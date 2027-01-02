from pathlib import Path
import json, subprocess, sys
if len(sys.argv)!=3: raise SystemExit("usage: python test_gate.py FIXTURE_DIR NEW_REPORT_DIR")
p=Path(sys.argv[1])
expected={"faithful_reordered":0,"same_total_swapped_amounts":1,"missing_line":1,"extra_line":1,"duplicate_key":2,"lost_leading_zero":1,"wrong_payment_status":1,"malformed_row":2,"invalid_numeric":2,"missing_file":2}
out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=False)
for name,code in expected.items():
    report=out/f"{name}.json"
    result=subprocess.run([sys.executable,"gate.py",str(p/"approved.csv"),str(p/f"{name}.csv"),"--report",str(report)],capture_output=True,text=True)
    j=json.loads(report.read_text())
    assert result.returncode==code,(name,result.returncode,code,j)
    assert j["status"]==("PASS" if code==0 else "BLOCK"),(name,j)
    print(name,code,j["status"])
r=out/"faithful_reordered.json";before=r.read_bytes()
result=subprocess.run([sys.executable,"gate.py",str(p/"approved.csv"),str(p/"faithful_reordered.csv"),"--report",str(r)])
assert result.returncode==2 and r.read_bytes()==before
print("existing report retained")
