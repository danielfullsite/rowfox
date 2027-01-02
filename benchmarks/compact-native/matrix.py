"""Compact research gate: all checks must pass to approve a candidate."""
import csv, json, os, random, statistics, subprocess, sys, time
from pathlib import Path

HERE=Path(__file__).resolve().parent
ADOPTION=HERE.parent/"adoption-challenge"

def run(cmd, *, check=False):
    t=time.perf_counter()
    p=subprocess.run([str(x) for x in cmd],capture_output=True)
    elapsed=time.perf_counter()-t
    if check and p.returncode:raise RuntimeError(p.stderr.decode(errors="replace")+p.stdout.decode(errors="replace"))
    return p,elapsed

def verify_status(p,expected,count=None):
    d=json.loads(p.stdout)
    assert p.returncode=={"PASS":0,"FAIL":1,"INVALID":2}[expected] and d["status"]==expected
    if count is not None:assert d["changed_rows"]==count and d["engine"]=="native"
    return d

def env(work,name,wheels):
    v=work/name
    run([sys.executable,"-m","venv",v],check=True)
    py=v/("Scripts/python.exe" if os.name=="nt" else "bin/python")
    run([py,"-m","pip","install","--no-deps","--no-index",*wheels],check=True)
    return py

def large_files(root,composite):
    root.mkdir()
    for name,changed in (("left.csv",False),("right.csv",True)):
        with (root/name).open("w",newline="",encoding="utf-8") as stream:
            writer=csv.writer(stream)
            writer.writerow(["store","invoice","amount","note"] if composite else ["id","region","amount","description"])
            for i in range(100000):
                amount=i+(1 if changed and i==12345 else -1 if changed and i==67890 else 0)
                writer.writerow([f"S{i//1000:03}",f"{i:07}",str(amount)+".00","item "+str(i%97)] if composite else [i,"R"+str(i%100),str(amount)+".00","item "+str(i%97)])
    return root/"left.csv",root/"right.csv"

def main():
    work=Path(sys.argv[1]).resolve();work.mkdir(exist_ok=False)
    old=work/"original";dd=work/"deepdiff";new=work/"candidate"
    for dest,requirements in ((old,["rowfox==0.7.8"]),(dd,["deepdiff==8.5.0","orderly-set==5.5.0"])):
        run([sys.executable,"-m","pip","download","--only-binary=:all:","--no-deps","-d",dest,*requirements],check=True)
    original=next(old.glob("*.whl"))
    p,_=run([sys.executable,HERE/"build_balanced.py",original,new])
    print(p.stdout.decode(errors="replace"),flush=True)
    if p.returncode:raise RuntimeError(p.stderr.decode(errors="replace"))
    candidate=next(new.glob("*.whl"))
    ddw=list(dd.glob("*.whl"))
    methods={"original":env(work,"orig-env",[original]),"candidate":env(work,"cand-env",[candidate]),"deepdiff":env(work,"dd-env",ddw)}
    data={"platform":sys.platform,"original_bytes":original.stat().st_size,"candidate_bytes":candidate.stat().st_size,"deepdiff_bytes":sum(x.stat().st_size for x in ddw),"cases_identical":0,"large":{}}
    for key in ("original","candidate"):
        p,_=run([methods[key],"-I","-m","rowfox","doctor"],check=True)
        assert b"native + python" in p.stdout
        p,_=run([methods[key],"-I","-m","rowfox","demo"],check=True)
        assert b"changed candidate bytes rejected: True" in p.stdout
    # Exercise the actual worker thresholds, including invalid input on either side.
    parallel={}
    for key in ("original","candidate"):
        result=work/(key+"-parallel.json")
        run([methods[key],"-I",HERE/"parallel_check.py",result],check=True)
        parallel[key]=json.loads(result.read_text())
    assert len(parallel["original"])==len(parallel["candidate"])==6
    for a,b in zip(parallel["original"],parallel["candidate"]):
        assert {k:v for k,v in a.items() if k!="seconds"}=={k:v for k,v in b.items() if k!="seconds"}
    data["parallel_validation"]=parallel
    # Preserve the existing benchmark timings and conditions; add exact text
    # reader parity as a precondition, including native JSON/XLSX entity cases.
    import hashlib
    outputs={}
    for key in ("original","candidate"):
        result=work/(key+"-text.json")
        run([methods[key],"-I",HERE/"text_parity.py",result],check=True)
        outputs[key]=result.read_bytes()
    assert outputs["original"]==outputs["candidate"]
    data["text_parity"]={"cases":len(json.loads(outputs["original"])),
                         "sha256":hashlib.sha256(outputs["candidate"]).hexdigest()}
    csv_outputs={}
    for key in ("original","candidate"):
        result=work/(key+"-csv-differential.json")
        run([methods[key],"-I",HERE/"csv_parity.py",result],check=True)
        csv_outputs[key]=result.read_bytes()
    assert csv_outputs["original"]==csv_outputs["candidate"]
    data["csv_differential"]={"cases":len(json.loads(csv_outputs["original"])),
                              "sha256":hashlib.sha256(csv_outputs["candidate"]).hexdigest()}
    sys.path.insert(0,str(ADOPTION));from fixtures import create
    fixtures=work/"fixtures";manifest=create(fixtures)
    def compare(m,c):
        f=[fixtures/manifest["source"],fixtures/c["path"]]
        if m=="deepdiff":return [methods[m],ADOPTION/"adapters/check.py","deepdiff",*f]
        return [methods[m],"-I","-m","rowfox","compare",*f,"--key","store","--key","invoice","--numeric","amount","--json"]
    for c in manifest["cases"]:
        a,_=run(compare("original",c));b,_=run(compare("candidate",c));d,_=run(compare("deepdiff",c))
        for p in (a,b,d):verify_status(p,c["expected"])
        assert a.stdout==b.stdout
        data["cases_identical"]+=1
    rng=random.Random(123)
    small=[]
    for _ in range(9):
        row={};order=list(methods);rng.shuffle(order)
        for m in order:
            r,row[m]=run(compare(m,manifest["cases"][0]));verify_status(r,"FAIL")
        small.append(row)
    data["small"]={"trials":small,"median_s":{m:statistics.median(x[m] for x in small) for m in methods}}
    for scenario,composite in (("single",False),("composite",True)):
        files=large_files(work/scenario,composite);trials=[]
        keys=["--key","store","--key","invoice"] if composite else ["--key","id"]
        for n in range(9):
            order=["original","candidate"];rng.shuffle(order);row={}
            for m in order:
                r,row[m]=run([methods[m],"-I","-m","rowfox","gate",*files,*keys,"--numeric","amount","--engine","native","--json"])
                verify_status(r,"FAIL",2)
            trials.append(row)
        dd_times=[]
        if composite:
            for n in range(3):
                r,t=run([methods["deepdiff"],ADOPTION/"adapters/check.py","deepdiff",*files]);verify_status(r,"FAIL");dd_times.append(t)
        med={m:statistics.median(x[m] for x in trials) for m in ("original","candidate")}
        if dd_times:med["deepdiff"]=statistics.median(dd_times)
        data["large"][scenario]={"trials":trials,"deepdiff_trials":dd_times,"median_s":med,"paired_ratio":statistics.median(x["candidate"]/x["original"] for x in trials)}
    checks={"size":data["candidate_bytes"]<data["deepdiff_bytes"],
            "small_speed":data["small"]["median_s"]["candidate"]<data["small"]["median_s"]["deepdiff"],
            "large_speed":data["large"]["composite"]["median_s"]["candidate"]<data["large"]["composite"]["median_s"]["deepdiff"],
            "no_single_regression":data["large"]["single"]["paired_ratio"]<=1,
            "no_composite_regression":data["large"]["composite"]["paired_ratio"]<=1,
            "correctness":data["cases_identical"]==22}
    data["approval_checks"]=checks
    (work/"results.json").write_text(json.dumps(data,indent=2)+"\n")
    print(json.dumps(data,indent=2),flush=True)
    if not all(checks.values()):raise SystemExit("BLOCK: at least one candidate approval check failed")
if __name__=="__main__":main()
