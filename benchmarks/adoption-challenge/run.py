"""Reproduce adoption-friction decisions with clean virtual environments.

Run once per environment, offline from per-method wheelhouses. See README.
"""
import hashlib
import json
import os
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path
from fixtures import create

ROOT = Path(__file__).resolve().parent
REQ = json.loads((ROOT / "requirements.json").read_text())
STATUS = {"PASS": 0, "FAIL": 1, "INVALID": 2}
def call(args, **kwargs):
    t = time.perf_counter()
    r = subprocess.run([str(x) for x in args], capture_output=True, text=True, **kwargs)
    return r, time.perf_counter() - t

def path_python(venv):
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

def command(method, py, source, candidate):
    if method == "rowfox":
        return [py, "-I", "-m", "rowfox", "compare", source, candidate,
                "--key", "store", "--key", "invoice", "--numeric", "amount", "--json"]
    return [py, ROOT / "adapters/check.py", method, source, candidate]

def decision(args, expected):
    r, elapsed = call(args)
    try:
        payload = json.loads(r.stdout)
    except (ValueError, TypeError):
        try: payload = json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError): payload = {}
    actual = payload.get("status")
    # Preserve raw process results. Do not interpret unrelated exceptions as INVALID.
    return dict(expected=expected, actual=actual, returncode=r.returncode,
                ok=actual==expected and r.returncode==STATUS[expected],
                elapsed_s=round(elapsed, 6), stdout=r.stdout, stderr=r.stderr)

def loc(path):
    return sum(bool(line.strip()) and not line.lstrip().startswith("#")
               for line in path.read_text().splitlines())

def main():
    manifest = create(ROOT/"fixtures")
    source = ROOT/"fixtures"/manifest["source"]
    first = manifest["cases"][0]
    results = dict(protocol="decisions only, not full-report equivalence; predownloaded wheels",
                   platform=platform.platform(), python=platform.python_version(),
                   fixture=manifest, methods={})
    for method, req in REQ.items():
        env = ROOT/"envs"/method
        if env.exists(): raise SystemExit(f"Refusing to reuse {env}: choose fresh envs")
        print("SETUP", method, flush=True)
        start = time.perf_counter()
        p, venv_secs = call([sys.executable, "-m", "venv", env])
        if p.returncode: raise RuntimeError(p.stderr)
        py = path_python(env)
        wheels = sorted((ROOT/"wheelhouse"/method).glob("*.whl"))
        packages_secs = 0.0
        if req:
            p, packages_secs = call([py,"-m","pip","install","--disable-pip-version-check",
                "--no-index","--find-links",ROOT/"wheelhouse"/method,"--only-binary=:all:",*req])
            if p.returncode:
                results["methods"][method] = {"install_error":p.stdout+p.stderr}
                print("INSTALL ERROR",method,p.stderr[-500:],flush=True);continue
        first_result = decision(command(method, py, source, ROOT/"fixtures"/first["path"]),first["expected"])
        cold = time.perf_counter()-start
        print(method,"FIRST",first_result["ok"],"cold",round(cold,2),flush=True)
        times = [first_result]
        for _ in range(2):
            times.append(decision(command(method,py,source,ROOT/"fixtures"/first["path"]),first["expected"]))
        cases = []
        for c in manifest["cases"]:
            result = decision(command(method,py,source,ROOT/"fixtures"/c["path"]),c["expected"])
            cases.append(dict(id=c["id"], **result))
            if not result["ok"]:
                print("MISMATCH",method,c["id"],result["actual"],result["returncode"],
                      result["stdout"][:200],result["stderr"][-250:],flush=True)
        p,_=call([py,"-m","pip","list","--format=json"])
        deps = [x for x in json.loads(p.stdout) if x["name"].lower() not in ("pip","setuptools","wheel")]
        glue = 0 if method=="rowfox" else sum(loc(ROOT/"adapters"/n) for n in [
            "policy.py","check.py",method.replace("-","_")+"_adapter.py"])
        results["methods"][method] = {
            "requirements":req,"installed_distributions":deps,"dependency_count":len(deps),
            "wheel_bytes":sum(x.stat().st_size for x in wheels),
            "wheels":[{"filename":x.name,"bytes":x.stat().st_size,
                       "sha256":hashlib.sha256(x.read_bytes()).hexdigest()} for x in wheels],
            "venv_s":round(venv_secs,6),"install_s":round(packages_secs,6),
            "clean_to_first_decision_s":round(cold,6),"first_decision_attempts":times,
            "median_first_decision_s":statistics.median(x["elapsed_s"] for x in times),
            "custom_nonblank_noncomment_lines":glue,
            "cases":cases,"passed":sum(c["ok"] for c in cases),"total":len(cases),
            "all_expected_exit_codes":all(c["returncode"]==STATUS[c["expected"]] for c in cases)
        }
        print("DONE",method,results["methods"][method]["passed"],"/",len(cases),flush=True)
        (ROOT/"results.json").write_text(json.dumps(results,indent=2,ensure_ascii=False)+"\n")
    return results

if __name__ == "__main__":
    main()
