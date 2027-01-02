"""Audit immutable compact candidate, adapt only the Windows ABI selector for other Python minors."""
import hashlib,json,os,platform,random,statistics,subprocess,sys,traceback
from pathlib import Path
TARGET=os.environ["GITHUB_SHA"]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def call(cmd,**kw):return subprocess.run([str(x) for x in cmd],**kw)
def med(xs):return statistics.median(xs)
def external_warm_probe(cmd):
    """Observe the child externally; do not import ctypes into its address space."""
    import tempfile
    def snapshot(pid):
        # Windows PeakWorkingSet64 is the same OS counter as PeakWorkingSetSize.
        ps=("$p=Get-Process -Id "+str(int(pid))+" -ErrorAction Stop; "
            "[pscustomobject]@{peak=[int64]$p.PeakWorkingSet64; modules=@($p.Modules | ForEach-Object {$_.FileName})} | ConvertTo-Json -Compress")
        p=call(["powershell.exe","-NoProfile","-NonInteractive","-Command",ps],capture_output=True,text=True,timeout=45,check=True)
        snap=json.loads(p.stdout)
        if not snap["modules"] or int(snap["peak"])<=0:raise RuntimeError("observer returned no usable data")
        if not all(isinstance(x,str) and x for x in snap["modules"]):raise RuntimeError("invalid module snapshot")
        return snap
    with tempfile.TemporaryFile(mode="w+t",encoding="utf-8") as stderr:
        proc=subprocess.Popen([str(x) for x in cmd],stdout=subprocess.PIPE,stdin=subprocess.PIPE,stderr=stderr,text=True,encoding="utf-8")
        try:
            first=json.loads(proc.stdout.readline())
            if first["phase"]!="work_done":raise RuntimeError("unexpected first phase")
            work=snapshot(first["pid"])
            proc.stdin.write("continue\n");proc.stdin.flush()
            last=json.loads(proc.stdout.readline())
            if last["phase"]!="metadata_done" or last["pid"]!=first["pid"]:raise RuntimeError("observer PID/phase mismatch")
            end=snapshot(last["pid"])
            proc.stdin.write("continue\n");proc.stdin.flush()
            extra=proc.stdout.read()
            if proc.wait(timeout=30) or extra.strip():raise RuntimeError("child did not exit cleanly")
            result=last["result"]
            result["peak_rss_bytes"]=int(work["peak"])
            # Keep every module seen at either checkpoint, without filtering paths.
            result["modules"]=sorted(set(work["modules"]+end["modules"]),key=str.lower)
            result["external_observation"]={"pid":first["pid"],"work_done":work,"metadata_done":end,"measurement":"PeakWorkingSet64 before metadata"}
            return result
        except Exception as exc:
            stderr.seek(0)
            raise RuntimeError(f"external observer failed: {exc}; child stderr: {stderr.read()}") from exc
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
def main():
    src=Path(sys.argv[1]).resolve();work=Path(sys.argv[2]).resolve()
    here=src/"benchmarks/compact-native"
    assert call(["git","-C",src,"rev-parse","HEAD"],capture_output=True,text=True,check=True).stdout.strip()==TARGET
    assert not call(["git","-C",src,"status","--porcelain"],capture_output=True,text=True,check=True).stdout.strip()
    hashes={p.name:sha(p) for p in here.glob("*.py")}
    changes={}
    if sys.version_info[:2]!=(3,12):
        assert sys.platform=="win32" and (3,10)<=sys.version_info[:2]<=(3,14)
        # Only ABI selection: other transformations and matrix.py are byte-identical.
        p=here/"build_balanced.py";s=p.read_text()
        assert s.count("sys.version_info[:2]!=(3,12)")==1
        s=s.replace("sys.version_info[:2]!=(3,12)","not ((3,10)<=sys.version_info[:2]<=(3,14))")
        p.write_text(s)
        changes[p.name]={"source":hashes[p.name],"adapted":sha(p)}
        p=here/"runtime_audit.py";s=p.read_text()
        assert s.count('"python312.dll"')==1
        s=s.replace('"python312.dll"','f"python{sys.version_info.major}{sys.version_info.minor}.dll"')
        p.write_text(s)
        changes[p.name]={"source":hashes[p.name],"adapted":sha(p)}
    assert sha(here/"matrix.py")==hashes["matrix.py"]
    p=call([sys.executable,here/"matrix.py",work])
    if not (work/"results.json").exists():raise RuntimeError("Matrix did not finish; inspect full logs")
    print("Matrix exit:",p.returncode,flush=True)
    sys.path.insert(0,str(here));from matrix import verify_status
    adapter=src/"benchmarks/adoption-challenge/adapters"
    probe=Path(__file__).with_name("probe.py").resolve()
    methods={m:work/f"{name}-env"/("Scripts/python.exe" if os.name=="nt" else "bin/python") for m,name in (("original","orig"),("candidate","cand"),("deepdiff","dd"))}
    # Use the matrix's exact 100k composite pair; tiny pair has exactly one changed row.
    tiny=work/"audit-tiny";tiny.mkdir()
    for n,a in [("left",10),("right",11)]:
        (tiny/(n+".csv")).write_text(f"store,invoice,amount,note\nS,1,{a},x\n",encoding="utf-8")
    scenarios={"tiny":(tiny/"left.csv",tiny/"right.csv"),"large":(work/"composite/left.csv",work/"composite/right.csv")}
    ledger={"target":TARGET,"python":sys.version,"platform":platform.platform(),"arch":platform.machine(),"adaptation":changes,"source_scripts":hashes,"matrix_exit":p.returncode,"wheels":{d+"/"+x.name:{"sha256":sha(x),"bytes":x.stat().st_size} for d in ("original","candidate","deepdiff") for x in (work/d).glob("*.whl")},"scenarios":{}}
    def persist():
        (work/"audit.json").write_text(json.dumps(ledger,indent=2)+"\n")
    checks={};rng=random.Random(8123)
    ledger["pip_checks"]={}
    for m,py in methods.items():
        p=call([py,"-m","pip","check"],capture_output=True,text=True)
        ledger["pip_checks"][m]={"returncode":p.returncode,"stdout":p.stdout,"stderr":p.stderr}
        checks[m+"_pip_check"]=p.returncode==0
    persist()
    for label,(left,right) in scenarios.items():
        raw={"cold_process":[],"warm_process":[]};ledger["scenarios"][label]=raw
        for i in range(15 if label=="tiny" else 5):
            order=list(methods);rng.shuffle(order);trial={};raw["cold_process"].append(trial)
            for m in order:
                cmd=([methods[m],adapter/"check.py","deepdiff",left,right] if m=="deepdiff" else [methods[m],"-I","-m","rowfox","gate",left,right,"--key","store","--key","invoice","--numeric","amount","--engine","native","--json"])
                import time
                t=time.perf_counter_ns();p=call(cmd,capture_output=True);elapsed=time.perf_counter_ns()-t
                trial[m]={"elapsed_ns":elapsed,"returncode":p.returncode,"stdout":p.stdout.decode(errors="replace"),"stderr":p.stderr.decode(errors="replace")}
                persist()
                assert p.returncode==1 and json.loads(p.stdout)["status"]=="FAIL"
        for i in range(5):
            order=list(methods);rng.shuffle(order);trial={}
            for m in order:
                cmd=[methods[m],"-I",probe,m,adapter,left,right,6 if label=="tiny" else 3]
                if os.name=="nt":
                    try:trial[m]=external_warm_probe(cmd)
                    except Exception as exc:
                        trial[m]={"error":str(exc)};raw["warm_process"].append(trial);persist();raise
                else:
                    p=call(cmd,capture_output=True,text=True)
                    if p.returncode:trial[m]={"error":p.stderr,"out":p.stdout};raw["warm_process"].append(trial);persist();raise RuntimeError(p.stderr)
                    trial[m]=json.loads(p.stdout)
            raw["warm_process"].append(trial);persist()
        raw["summary"]={}
        for m in methods:
            raw["summary"][m]={"cold_process_ns":med([t[m]["elapsed_ns"] for t in raw["cold_process"]]),"import_ns":med([t[m]["import_ns"] for t in raw["warm_process"]]),"first_call_ns":med([t[m]["work_ns"][0] for t in raw["warm_process"]]),"warm_call_ns":med([med(t[m]["work_ns"][1:]) for t in raw["warm_process"]]),"peak_rss_bytes":med([t[m]["peak_rss_bytes"] for t in raw["warm_process"]])}
        checks[label+"_candidate_no_additional_python_distributions"]=all(set(k.lower() for k in t["candidate"]["metadata_requires"])<= {"pip","setuptools","rowfox"} for t in raw["warm_process"])
        checks[label+"_cold_parity"]=all(t["original"]["stdout"]==t["candidate"]["stdout"] for t in raw["cold_process"])
        checks[label+"_warm_parity"]=all(t["original"]["results"]==t["candidate"]["results"] and all(x=="FAIL" for x in t["deepdiff"]["results"]) for t in raw["warm_process"])
        # Report additional metrics separately, no change to 18-control gate.
        for metric in ("cold_process_ns","import_ns","first_call_ns","warm_call_ns","peak_rss_bytes"):
            s=raw["summary"];checks[label+"_"+metric+"_no_regression"]=s["candidate"][metric]<=s["original"][metric]
            checks[label+"_"+metric+"_beats_deepdiff"]=s["candidate"][metric]<s["deepdiff"][metric]
        if os.name=="nt":
            roots=[]
            module_bad=[]
            for t in raw["warm_process"]:
                c=t["candidate"];base=Path(c["base_prefix"]);prefix=Path(c["prefix"])
                for item in c["modules"]:
                    q=Path(item);name=q.name.lower()
                    if name.startswith(("vcruntime","msvcp")) and q.parent.resolve()!=base.resolve():module_bad.append(item)
                    if name.startswith("msvcp"):module_bad.append(item)
                    system=Path(os.environ["SystemRoot"])
                    if not any(q.resolve().is_relative_to(x.resolve()) for x in (base,prefix,system)):
                        module_bad.append(item)
            raw["unexpected_loaded_paths"]=sorted(set(module_bad));checks[label+"_windows_loaded_modules"]=not module_bad
        ledger["checks"]=checks;persist()
    ledger["all_additional_checks"]=all(checks.values()) and ledger["matrix_exit"]==0;persist()
    print("AUDIT SUMMARY",json.dumps({k:{"summary":v["summary"],"unexpected_loaded_paths":v.get("unexpected_loaded_paths")} for k,v in ledger["scenarios"].items()},indent=2))
    print("AUDIT CHECKS",json.dumps(checks,indent=2))
    if not ledger["all_additional_checks"]:raise SystemExit("BLOCK: additional certification checks failed")
if __name__=="__main__":main()
