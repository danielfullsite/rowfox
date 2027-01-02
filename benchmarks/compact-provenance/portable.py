"""Independent packaging experiment, not a certified successor or release."""
import hashlib,json,os,platform,re,subprocess,sys,zipfile
from pathlib import Path
src=Path(sys.argv[1]).resolve()
work=Path(sys.argv[2]).resolve();work.mkdir(exist_ok=False)
here=src/"benchmarks/compact-native"
def run(*a,**kw):return subprocess.run([str(x) for x in a],check=True,**kw)
def capture(*a):return run(*a,capture_output=True,text=True).stdout.strip()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert capture("git","-C",src,"rev-parse","HEAD")=="13de1144607920d5b4599dfc38b4a8d52fd7a2e5"
assert not capture("git","-C",src,"status","--porcelain")
run(sys.executable,"-m","pip","download","--only-binary=:all:","--no-deps","-d",work/"original","rowfox==0.7.8")
original=next((work/"original").glob("*.whl"))
build_env=os.environ.copy()
if sys.platform=="darwin":
    assert platform.machine()=="arm64", "This experiment is specifically macOS arm64"
    build_env["MACOSX_DEPLOYMENT_TARGET"]="11.0"
run(sys.executable,here/"build_balanced.py",original,work/"candidate",env=build_env)
local=next((work/"candidate").glob("*.whl"))
dest=work/"portable";dest.mkdir()
if sys.platform=="linux":
    run(sys.executable,"-m","auditwheel","show",local)
    run(sys.executable,"-m","auditwheel","repair","--plat","manylinux_2_24_x86_64","--wheel-dir",dest,local)
    portable=next(dest.glob("*.whl"))
    run(sys.executable,"-m","auditwheel","show",portable)
else:
    import shutil
    with zipfile.ZipFile(local) as z:
        item=next(n for n in z.namelist() if n.startswith("rowfox/_scan") and n.endswith(".so"))
        native=work/Path(item).name;native.write_bytes(z.read(item))
    loads=capture("otool","-l",native);print(loads,flush=True)
    versions=re.findall(r"\bminos\s+(\d+(?:\.\d+)+)",loads)
    assert versions and all(tuple(map(int,v.split("."))) <= (11,0) for v in versions),versions
    assert capture("lipo","-archs",native)=="arm64"
    run("otool","-L",native);run("codesign","--verify","--strict",native)
    tag=capture(sys.executable,"-m","wheel","tags","--platform-tag","macosx_11_0_arm64",local).splitlines()[-1]
    portable=dest/Path(tag).name
    shutil.copyfile(local.parent/Path(tag).name,portable)
    # Retain r13's compression strategy after metadata change.
    sys.path.insert(0,str(here));from recompress import recompress
    tight=portable.with_suffix(".tmp");recompress(portable,tight)
    if tight.stat().st_size<portable.stat().st_size:tight.replace(portable)
    else:tight.unlink()
# Packaging must not alter runtime content, or silently add a dependency.
def runtime(p):
    with zipfile.ZipFile(p) as z:
        return {n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()
                if not n.endswith("/") and ".dist-info/" not in n}
assert runtime(local)==runtime(portable), "Retag/repair altered runtime contents"
report={"original":{"file":original.name,"bytes":original.stat().st_size,"sha256":sha(original)},
        "local":{"file":local.name,"bytes":local.stat().st_size,"sha256":sha(local)},
        "portable":{"file":portable.name,"bytes":portable.stat().st_size,"sha256":sha(portable)},
        "runner":platform.platform(),"under_deepdiff_installed_wheels_98180_bytes":portable.stat().st_size<98180}
print("PORTABLE_BUILD",json.dumps(report),flush=True)
for name,wheel in (("orig",original),("cand",portable)):
    v=work/(name+"-env")
    run(sys.executable,"-m","venv",v)
    py=v/"bin/python"
    run(py,"-m","pip","install","--no-deps","--no-index",wheel)
    run(py,"-m","pip","check")
    run(py,"-I","-m","rowfox","doctor")
    run(py,"-I","-m","rowfox","demo")
    for kind in ("csv","text"):
        run(py,"-I",here/(kind+"_parity.py"),work/(name+"-"+kind+".json"))
for kind in ("csv","text"):
    assert (work/("orig-"+kind+".json")).read_bytes()==(work/("cand-"+kind+".json")).read_bytes()
print("PORTABLE_PARITY",json.dumps({k:sha(work/("cand-"+k+".json")) for k in ("csv","text")}),flush=True)
