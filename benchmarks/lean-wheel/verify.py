"""Verify the original vs candidate wheel using the Adoption Challenge fixtures."""
import argparse, hashlib, json, os, platform, statistics, subprocess, sys, tempfile, time, zipfile
from pathlib import Path

def run(args, cwd=None, env=None):
    start=time.perf_counter()
    p=subprocess.run([str(v) for v in args],capture_output=True,cwd=cwd,env=env)
    return p, round(time.perf_counter()-start,6)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("original",type=Path);p.add_argument("candidate",type=Path)
    p.add_argument("fixtures",type=Path);p.add_argument("output",type=Path)
    args=p.parse_args()
    wheels=[args.original.resolve(),args.candidate.resolve()]
    fixtures=args.fixtures.resolve()
    manifest=json.loads((fixtures/"manifest.json").read_text())
    data={"platform":platform.platform(),"python":platform.python_version(),"wheels":[],"identical_case_reports":0,"cases":[],"paired_first_decision_s":[]}
    with zipfile.ZipFile(wheels[0]) as a,zipfile.ZipFile(wheels[1]) as b:
        assert {n for n in a.namelist() if not n.endswith("/")}=={n for n in b.namelist() if not n.endswith("/")}
        changed=[n for n in a.namelist() if not n.endswith("/") and a.read(n)!=b.read(n)]
        native=[n for n in changed if n.endswith((".so",".pyd")) and "/_scan." in n]
        assert not changed or (len(changed)==2 and len(native)==1 and any(n.endswith(".dist-info/RECORD") for n in changed)),changed
        assert wheels[1].stat().st_size<=wheels[0].stat().st_size
        data["size_reduced"]=wheels[1].stat().st_size<wheels[0].stat().st_size
        data["changed_members"]=changed
    with tempfile.TemporaryDirectory(prefix="rowfox-wheel-test-") as tmp:
        root=Path(tmp); interpreters=[]
        for i,wheel in enumerate(wheels):
            v=root/str(i)
            r,venv=run([sys.executable,"-m","venv",v]);assert r.returncode==0,r.stderr
            py=v/("Scripts/python.exe" if os.name=="nt" else "bin/python");interpreters.append(py)
            r,install=run([py,"-m","pip","install","--disable-pip-version-check","--no-index","--no-deps",wheel]);assert r.returncode==0,r.stderr
            r,doctor=run([py,"-I","-m","rowfox","doctor"]);assert r.returncode==0 and b"native + python" in r.stdout
            r,demo=run([py,"-I","-m","rowfox","demo"]);assert r.returncode==0 and b"changed candidate bytes rejected: True" in r.stdout
            data["wheels"].append(dict(filename=wheel.name,bytes=wheel.stat().st_size,sha256=hashlib.sha256(wheel.read_bytes()).hexdigest(),venv_s=venv,install_s=install,doctor_s=doctor,demo_s=demo))
        def verdict(py, case):
            return run([py,"-I","-m","rowfox","compare",fixtures/manifest["source"],fixtures/case["path"],"--key","store","--key","invoice","--numeric","amount","--json"])
        for case in manifest["cases"]:
            a,_=verdict(interpreters[0],case); b,_=verdict(interpreters[1],case)
            assert a.returncode==b.returncode=={"PASS":0,"FAIL":1,"INVALID":2}[case["expected"]]
            assert a.stdout==b.stdout and json.loads(a.stdout)["status"]==case["expected"],case["id"]
            data["cases"].append({"case":case["id"],"status":case["expected"],"exit":a.returncode,"identical_stdout":True})
            data["identical_case_reports"]+=1
        case=manifest["cases"][0]
        for n in range(10):
            pair={}
            for i in ([0,1] if n%2==0 else [1,0]):
                p,t=verdict(interpreters[i],case);assert p.returncode==1
                pair[["original","candidate"][i]]=t
            data["paired_first_decision_s"].append(pair)
        data["median_s"]={k:statistics.median(t[k] for t in data["paired_first_decision_s"]) for k in ["original","candidate"]}
    args.output.write_text(json.dumps(data,indent=2)+"\n")
    print(json.dumps({k:v for k,v in data.items() if k not in ("cases","paired_first_decision_s")},indent=2))

if __name__=="__main__":main()
