"""Independent evidence only; never changes the r13 approval gate."""
import hashlib, json, os, platform, subprocess, sys, tempfile, zipfile
from pathlib import Path

TARGET = "13de1144607920d5b4599dfc38b4a8d52fd7a2e5"
SRC = Path(sys.argv[1]).resolve()
WORK = Path(sys.argv[2]).resolve()
WORK.mkdir(exist_ok=False)
def run(*args, **kwargs):
    return subprocess.run([str(a) for a in args], check=True, **kwargs)
def capture(*args):
    return run(*args, capture_output=True, text=True).stdout.strip()
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def report(kind, value):
    print(kind, json.dumps(value, ensure_ascii=True, sort_keys=True), flush=True)

assert capture("git", "-C", SRC, "rev-parse", "HEAD") == TARGET
assert not capture("git", "-C", SRC, "status", "--porcelain")
here = SRC / "benchmarks/compact-native"
hashes = {p.name: sha(p) for p in here.glob("*.py")}
if sys.platform == "win32" and sys.version_info[:2] != (3, 12):
    for name, old, new in [
        ("build_balanced.py", "sys.version_info[:2]!=(3,12)", "not ((3,10)<=sys.version_info[:2]<=(3,14))"),
        ("runtime_audit.py", '"python312.dll"', 'f"python{sys.version_info.major}{sys.version_info.minor}.dll"')]:
        p = here / name
        s = p.read_text()
        assert s.count(old) == 1
        p.write_text(s.replace(old, new))
assert sha(here/"matrix.py") == hashes["matrix.py"]
report("SOURCE", {"commit": TARGET, "python": sys.version, "platform": platform.platform(), "hashes": hashes,
                  "adaptations": {p.name:sha(p) for p in here.glob("*.py") if sha(p)!=hashes[p.name]}})
run(sys.executable, "-m", "pip", "download", "--only-binary=:all:", "--no-deps", "-d", WORK/"original", "rowfox==0.7.8")
original = next((WORK/"original").glob("*.whl"))
run(sys.executable, here/"build_balanced.py", original, WORK/"candidate")
candidate = next((WORK/"candidate").glob("*.whl"))
report("WHEELS", {p.name:{"sha256":sha(p),"bytes":p.stat().st_size} for p in [original,candidate]})
def env(name, wheels):
    v = WORK/name
    run(sys.executable, "-m", "venv", v)
    py = v/("Scripts/python.exe" if os.name=="nt" else "bin/python")
    if wheels:
        run(py,"-m","pip","install","--no-index","--no-deps",*wheels)
    run(py,"-m","pip","check")
    return py
def native_path(wheel):
    root = WORK/(wheel.parent.name+"-unpacked")
    with zipfile.ZipFile(wheel) as z:
        z.extractall(root)
    return next((root/"rowfox").glob("_scan*.pyd" if os.name=="nt" else "_scan*.so"))
if os.name!="nt":
    native=native_path(candidate)
    if sys.platform=="linux":
        run(sys.executable,"-m","auditwheel","show",candidate)
        run("readelf","-d",native)
        run("readelf","--version-info",native)
    else:
        run("otool","-l",native)
        run("otool","-L",native)
        run("codesign","--verify","--strict",native)
    py=env("candidate-env",[candidate])
    run(py,"-I","-m","rowfox","doctor")
    run(py,"-I","-m","rowfox","demo")
    run(py,"-I",here/"csv_parity.py",WORK/"csv.json")
    run(py,"-I",here/"text_parity.py",WORK/"text.json")
    report("PORTABILITY_SMOKE", {"csv_sha256":sha(WORK/"csv.json"),"text_sha256":sha(WORK/"text.json"),
                                "actual_runner":platform.platform(),"wheel":candidate.name,
                                "note":"No platform relabeling or claim about untested older systems."})
    sys.exit(0)

import pefile
run(sys.executable,"-m","pip","download","--only-binary=:all:","--no-deps","-d",WORK/"deepdiff","deepdiff==8.5.0","orderly-set==5.5.0")
methods={"clean":env("clean-env",[]),"original":env("original-env",[original]),"candidate":env("candidate-env",[candidate]),
         "deepdiff":env("deepdiff-env", list((WORK/"deepdiff").glob("*.whl")))}
left,right=WORK/"left.csv",WORK/"right.csv"
left.write_text("store,invoice,amount,note\nS,1,10,x\n")
right.write_text("store,invoice,amount,note\nS,1,11,x\n")
# Target process imports no observation libraries before the baseline snapshot.
child = WORK/"child.py"
child.write_text('''import sys, os
def stage(name):
    print(str(os.getpid())+" "+name, flush=True)
    if not sys.stdin.readline(): raise SystemExit(2)
stage("startup")
import ctypes
stage("ctypes")
import json, time
from pathlib import Path
stage("stdlib")
method, left, right = sys.argv[1:]
if method in ("original","candidate"):
    import rowfox
    stage("rowfox")
    import rowfox.cli
    stage("rowfox.cli")
    from rowfox.gate import gate
    stage("rowfox.gate")
    import rowfox._scan
    stage("rowfox._scan")
    d=gate(left,right,["store","invoice"],["amount"],engine="native")
    assert d["engine"]=="native" and d["changed_rows"]==1 and d["status"]=="FAIL"
    stage("native-call")
elif method=="deepdiff":
    from deepdiff import DeepDiff
    stage("deepdiff")
    assert DeepDiff({"k":1},{"k":2})
    stage("deepdiff-call")
from ctypes import wintypes
stage("wintypes")
for name in ("kernel32","psapi"):
    ctypes.WinDLL(name)
    stage(name)
import importlib.metadata
stage("metadata")
''')
def snapshot(pid):
    # Out-of-process observer; no DLL enumeration code is loaded in the target.
    command=f"(Get-Process -Id {pid} -ErrorAction Stop).Modules | ForEach-Object {{ $_.FileName }}"
    return sorted(set(capture("powershell.exe","-NoProfile","-NonInteractive","-Command",command).splitlines()),key=str.lower)
all_paths=set()
for name,py,flags in [("base-no-site",Path(sys.executable),["-I","-S"]),("base",Path(sys.executable),["-I"])]+[(n,p,["-I"]) for n,p in methods.items()]:
    mode=name if name in methods else "clean"
    proc=subprocess.Popen([str(py),*flags,str(child),mode,str(left),str(right)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    prev=set();first=None;stages=[]
    try:
        for line in proc.stdout:
            pid,stage=line.strip().split(" ",1)
            paths=set(snapshot(int(pid)));all_paths.update(paths)
            hits=sorted(x for x in paths if Path(x).name.lower()=="msvcp_win.dll")
            if hits and first is None:first=stage
            stages.append({"stage":stage,"pid":int(pid),"msvcp_win":hits,"new_modules":sorted(paths-prev,key=str.lower),"all_modules":sorted(paths,key=str.lower)})
            prev=paths
            proc.stdin.write("\n");proc.stdin.flush()
        if proc.wait(timeout=30):raise RuntimeError("target exited unsuccessfully "+name)
    finally:
        if proc.poll() is None:proc.kill();proc.wait()
    report("DLL_STAGES", {"method":name,"first_msvcp_win_stage":first,"stages":stages})
# Static direct/delay edges from loaded binaries, including actual native extension.
all_paths.add(str(native_path(candidate)))
def imports(path):
    pe=pefile.PE(path,fast_load=True)
    try:
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"]])
        return {k:[x.dll.decode("ascii",errors="replace").lower() for x in getattr(pe,k,())] for k in ("DIRECTORY_ENTRY_IMPORT","DIRECTORY_ENTRY_DELAY_IMPORT")}
    finally:pe.close()
for p in sorted(all_paths,key=str.lower):
    try:report("PE_EDGES", {"path":p,"imports":imports(p)})
    except Exception as e:report("PE_READ_ERROR",{"path":p,"error":str(e)})
