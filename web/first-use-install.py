"""Compare time to first purpose-appropriate result on isolated Python environments."""
import json, os, subprocess, sys, tempfile, time, venv
from pathlib import Path
OUT=Path(os.environ.get("ROWFOX_README_CAPTURES","readme-captures"))
OUT.mkdir(exist_ok=True)
PACKAGES={"Rowfox":"rowfox==0.7.8","DuckDB":"duckdb","Polars":"polars"}
OBS=[]
def run(args,cwd):
    start=time.perf_counter()
    p=subprocess.run(args,cwd=cwd,text=True,capture_output=True,timeout=120)
    return {"seconds":round(time.perf_counter()-start,3),"exit":p.returncode,"stdout":p.stdout[-1800:],"stderr":p.stderr[-1800:]}
def save(): (OUT/"first-use-install.json").write_text(json.dumps(OBS,indent=2))
for trial in range(3):
    names=list(PACKAGES); names=names[trial:]+names[:trial]
    for name in names:
        record={"tool":name,"trial":trial+1,"requested":PACKAGES[name],"python":sys.version}
        try:
            with tempfile.TemporaryDirectory() as tmp:
                d=Path(tmp);start=time.perf_counter();venv.EnvBuilder(with_pip=True).create(d/"env")
                record["venv_s"]=round(time.perf_counter()-start,3)
                py=d/"env"/"bin"/"python"
                record["install"]=run([str(py),"-m","pip","install","--no-cache-dir",PACKAGES[name]],d)
                if record["install"]["exit"]!=0: raise RuntimeError("installation failed")
                record["version"]=run([str(py),"-c",f"import importlib.metadata as m; print(m.version({name.lower()!r}))"],d)
                (d/"source.csv").write_text("id,amount\nA,25\nB,75\n")
                (d/"candidate.csv").write_text("id,amount\nA,75\nB,25\n")
                if name=="Rowfox":
                    command=[str(py),"-m","rowfox","compare","source.csv","candidate.csv","--key","id","--numeric","amount"]
                    expected_exit=1;expected_text="FAIL"
                elif name=="DuckDB":
                    command=[str(py),"-c","import duckdb; print(duckdb.sql(\"SELECT sum(amount) FROM 'source.csv'\").fetchall()[0][0])"]
                    expected_exit=0;expected_text="100"
                else:
                    command=[str(py),"-c","import polars as pl; print(pl.read_csv('source.csv')['amount'].sum())"]
                    expected_exit=0;expected_text="100"
                record["first_check"]=run(command,d)
                record["expected_result"]=expected_text
                record["pass"]=record["first_check"]["exit"]==expected_exit and expected_text in record["first_check"]["stdout"]
        except Exception as exc: record["error"]=str(exc);record["pass"]=False
        OBS.append(record);save()
        print(name,trial+1,"PASS" if record.get("pass") else "FAIL",flush=True)
assert len(OBS)==9 and all(r.get("pass") for r in OBS),"At least one first-use check failed; investigate before interpreting times"
