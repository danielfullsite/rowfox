"""Deterministic generated benchmark; separate generator/verifier processes."""
import argparse,array,csv,hashlib,json,os,random,resource,subprocess,sys,tempfile,time
from pathlib import Path
from generic_csv_reference import digest

def verify_expected(r,n):
    changed=(n+9)//10
    assert (r["source_rows"],r["candidate_rows"],r["matched_rows"],r["missing_rows"],r["added_rows"],r["changed_rows"],r["findings_total"])==(n,n,n,0,0,changed,changed)
    assert r["findings"]==[{"code":"CHANGED_CELL","row":["中",f"{i:09d}"],"field":"value","expected":"quoted,\"\nvalue","actual":"updated"} for i in range(0,min(n,50000),10)]

def main():
    p=argparse.ArgumentParser();p.add_argument("--rows",type=int,default=10_000_000);p.add_argument("--max-db-bytes",type=int,default=4*2**30);p.add_argument("--workdir",type=Path,default=Path("."));a=p.parse_args()
    n=a.rows
    if not 50_001<=n<=100_000_000:raise ValueError("benchmark size must exceed report cap and fit fixture key bounds")
    with tempfile.TemporaryDirectory(prefix="rowfox-scale-fixture-",dir=a.workdir) as tmp:
        root=Path(tmp);source,candidate=root/"a.csv",root/"b.csv"
        start=time.perf_counter()
        order=array.array("I",range(n));random.Random(1401).shuffle(order)
        for path,seq,edit in [(source,range(n),False),(candidate,order,True)]:
            with path.open("w",encoding="utf8",newline="") as f:
                w=csv.writer(f);w.writerow(["region","id","value"])
                for i in seq:w.writerow(["á" if i%2 else "中",f"{i:09d}","updated" if edit and i%10==0 else 'quoted,"\nvalue'])
        del order
        generator_seconds=time.perf_counter()-start
        pins=[digest(source),digest(candidate)]
        sizes=[source.stat().st_size,candidate.stat().st_size]
        report=root/"report.json"
        cmd=[sys.executable,str(Path(__file__).with_name("generic_csv_reference.py").resolve()),str(source),str(candidate),"--key","region","--key","id","--workdir",str(root),"--max-db-bytes",str(a.max_db_bytes)]
        start=time.perf_counter()
        with report.open("w") as out:proc=subprocess.run(cmd,stdout=out,stderr=subprocess.PIPE,text=True)
        verifier_seconds=time.perf_counter()-start
        assert proc.returncode==1,(proc.returncode,proc.stderr,report.read_text()[:200])
        r=json.loads(report.read_text())
        verify_expected(r,n)
        assert pins==[r["source_sha256"],r["candidate_sha256"]]==[digest(source),digest(candidate)]
        assert not list(root.glob("rowfox-reference-*"))
        print(json.dumps({"status":"PASS","rows_per_input":n,"input_bytes":sizes,"input_sha256":pins,"generator_seconds":generator_seconds,"verifier_wall_seconds_including_process_start":verifier_seconds,"verifier_peak_rss_mib":resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss/1024,"max_db_bytes":a.max_db_bytes,"oracle":"seeded full permutation, exact generated composite keys and every tenth value edit; full counts, first 5000 findings, input hashes and cleanup checked"},indent=2))
if __name__=="__main__":main()
