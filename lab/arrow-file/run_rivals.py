"""Fresh processes on identical compressed input files; preserve failed outcomes."""
import argparse,json,os,subprocess,sys,tempfile,random
from pathlib import Path
from file_workload import prepare
p=argparse.ArgumentParser();p.add_argument("--rows",type=int,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--buckets",type=int,default=128)
a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
if hasattr(os,"sched_setaffinity"):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
methods=["rowfox","polars","duckdb","pandas"];random.Random(1902).shuffle(methods)
results=[]
with tempfile.TemporaryDirectory() as d:
    root=Path(d);inputs=root/"inputs";inputs.mkdir();scratch=root/"scratch";scratch.mkdir()
    _,_,prepared=prepare(a.rows,inputs);print(json.dumps(prepared),flush=True)
    for method in methods:
        result=a.output/(method+".json");log=a.output/(method+".log")
        with log.open("w") as f:
            proc=subprocess.run([sys.executable,str(Path(__file__).with_name("file_workload.py")),"--rows",str(a.rows),"--scratch",str(scratch),"--prepared",str(inputs),"--buckets",str(a.buckets),"--method",method,"--output",str(result)],stdout=f,stderr=subprocess.STDOUT)
        r=json.loads(result.read_text()) if proc.returncode==0 else None
        rec={"method":method,"exit_code":proc.returncode,"proof":r}
        results.append(rec);print(json.dumps(rec),flush=True)
        assert not list(scratch.iterdir()),"Scratch leftover"
    proof={"rows_per_file":a.rows,"prepared":prepared,"method_order":methods,"results":results}
    (a.output/"summary.json").write_text(json.dumps(proof,indent=2)+"\n")
    valid=[r["proof"] for r in results if r["proof"]]
    assert len(valid)==4 and len({r["report_sha256"] for r in valid})==1 and len({tuple(r["file_sha256"]) for r in valid})==1
