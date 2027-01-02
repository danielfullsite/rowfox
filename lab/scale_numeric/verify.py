"""Deterministic fixture and full independent formula oracle. No network."""
import argparse, hashlib, json, os, platform, resource, subprocess, tempfile, time
from decimal import Decimal
from pathlib import Path
from rowfox.scale import compare_scaled
def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--rows",type=int,required=True)
    p.add_argument("--fixture",type=Path,required=True)
    p.add_argument("--scratch",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    opt=p.parse_args();n=opt.rows
    assert 100_000<=n<=100_000_000
    scratch=opt.scratch.resolve();fixture=opt.fixture.resolve()
    with tempfile.TemporaryDirectory(prefix="numeric-fixture-",dir=scratch) as d:
        root=Path(d);a=root/"a.csv";b=root/"b.csv"
        subprocess.run([str(fixture),"gen",str(n),str(a),str(b)],check=True)
        subprocess.run([str(fixture),"verify",str(n),str(a),str(b)],check=True)
        hashes=[sha(a),sha(b)]
        start=time.monotonic()
        report=compare_scaled(a,b,["region","id"],["amount"],"0",scratch=root)
        elapsed=time.monotonic()-start
        assert [sha(a),sha(b)]==hashes
        changes=(n+96)//97;low=(n+99)//100;overlap=(n+9699)//9700
        cents=100*(n-low)-low
        mills=1000*(n-low-changes+overlap)-10*(low-overlap)+2000*changes
        totals=[{"field":"amount","source":str(Decimal(cents).scaleb(-2)),"candidate":str(Decimal(mills).scaleb(-3)),"equal":False}]
        findings=[{"code":"MISSING_COLUMN","field":"obsolete"},{"code":"ADDED_COLUMN","field":"newfield"}]
        for parity,region in [(0,"A"),(1,"é")]:
            for i in range(97*parity,n,194):
                if len(findings)>=5000:break
                findings.append({"code":"CHANGED_CELL","row":[region,f"{i:09}"],"field":"amount","expected":"-0.01" if i%100==0 else "1","actual":"2"})
        expected={"schema":"reportrift.compare.v1","status":"FAIL","source_sha256":hashes[0],"candidate_sha256":hashes[1],
            "source_rows":n,"candidate_rows":n,"matched_rows":n,"missing_rows":0,"added_rows":0,"changed_rows":changes,
            "findings":findings,"totals":totals,"tolerance":"0","key_columns":["region","id"],
            "scope":"Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."}
        if changes+2>5000:expected.update(findings_total=changes+2,findings_truncated=True)
        assert report==expected,[(k,str(report.get(k))[:200],str(v)[:200]) for k,v in expected.items() if report.get(k)!=v]
        assert set(root.iterdir())=={a,b}
        proof={"oracle":"PASS","report_status":report["status"],"rows_per_side":n,"changed_rows":changes,"findings_total":changes+2,
               "numeric_totals":totals,"seconds":elapsed,"hashes":hashes,"report_sha256":hashlib.sha256(json.dumps(report,sort_keys=True).encode()).hexdigest(),
               "input_bytes":[a.stat().st_size,b.stat().st_size],"platform":platform.platform(),"cpu_affinity":sorted(os.sched_getaffinity(0)),
               "child_peak_rss_kib":resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,"fd_limit":list(resource.getrlimit(resource.RLIMIT_NOFILE))}
        opt.output.write_text(json.dumps(proof,indent=2)+"\n");print(json.dumps(proof),flush=True)
if __name__=="__main__":main()
