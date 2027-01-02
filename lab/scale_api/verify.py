"""Build the sibling C++ fixture generator, then validate the full scale API."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import time
from rowfox.scale import compare_scaled

def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def verify(n,fixture,scratch):
    with tempfile.TemporaryDirectory(dir=scratch) as d:
        root=Path(d);a,b=root/"a.csv",root/"b.csv"
        subprocess.run([fixture,"gen",str(n),a,b],check=True)
        subprocess.run([fixture,"verify",str(n),a,b],check=True)
        hashes=[sha(a),sha(b)]
        start=time.perf_counter()
        result=compare_scaled(a,b,["region","id"],scratch=root)
        elapsed=time.perf_counter()-start
        changes=(n+96)//97
        assert result["schema"]=="reportrift.compare.v1" and result["status"]=="FAIL"
        assert [result[k] for k in ("source_rows","candidate_rows","matched_rows","changed_rows","findings_total","missing_rows","added_rows")]==[n,n,n,changes,changes,0,0]
        assert [result["source_sha256"],result["candidate_sha256"]]==hashes==[sha(a),sha(b)]
        ids=sorted(range(0,n,97),key=lambda i:(i%2,i))[:5000]
        expected=[dict(code="CHANGED_CELL",row=["é" if i%2 else "A",f"{i:09d}"],field="value",expected='q,\n"é"' if i%100==0 else "x",actual="y") for i in ids]
        assert result["findings"]==expected and result["findings_truncated"] and result["totals"]==[] and result["key_columns"]==["region","id"]
        assert sorted(p.name for p in root.iterdir())==["a.csv","b.csv"]
        found=result.pop("findings")
        result["findings_sha256"]=hashlib.sha256(json.dumps(found,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
        result["retained_findings"]=len(found);result["compare_wall_seconds"]=elapsed
        result["validation"]="PASS: standard API report, expected FAIL, source and candidate hashes, all counts, exact first 5000 findings and cleanup"
        return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rows",type=int,choices=[1_000_000,100_000_000],required=True)
    p.add_argument("--fixture",type=Path,required=True)
    p.add_argument("--scratch",type=Path,required=True)
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    r=verify(args.rows,args.fixture.resolve(strict=True),args.scratch.resolve(strict=True))
    data=json.dumps(r,ensure_ascii=False,indent=2)+"\n"
    if args.output:
        with args.output.open("x",encoding="utf8") as f:f.write(data)
    print(data,end="")
