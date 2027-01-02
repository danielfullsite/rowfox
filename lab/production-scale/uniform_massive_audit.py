"""Independently check a fully shuffled synthetic fixture, under explicit disk/FD budgets."""
import argparse
import hashlib
import json
import os
import platform
import resource
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rows",type=int,default=100_000_000)
    p.add_argument("--seed",type=int,default=20270102)
    p.add_argument("--workdir",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();n=a.rows
    if not 2<=n<=100_000_000:raise SystemExit("row count outside supported range")
    if not 0<=a.seed<2**64:raise SystemExit("seed outside uint64")
    if not a.workdir.is_dir():raise SystemExit("explicit existing scratch directory required")
    soft,_=resource.getrlimit(resource.RLIMIT_NOFILE)
    if soft!=resource.RLIM_INFINITY and soft<64:raise SystemExit("need >=64 descriptors before generation")
    free=shutil.disk_usage(a.workdir).free
    # Two 20-byte records and two spill copies, with explicit spare capacity.
    minimum=100*n+2*1024**3 if n<100_000_000 else 10_000_000_000
    if free<minimum:raise SystemExit("insufficient scratch space before generation")
    gen=ROOT/"make_uniform_fixture";verifier=ROOT/"native_partition_2048";oracle=ROOT/"verify_uniform_fixture"
    with tempfile.TemporaryDirectory(dir=a.workdir,prefix="rowfox-uniform-") as tmp:
        d=Path(tmp);source=d/"source.csv";candidate=d/"candidate.csv"
        start=time.perf_counter()
        generated=subprocess.run([str(gen),str(n),str(a.seed),str(source),str(candidate)],
            check=True,capture_output=True,text=True)
        generation=time.perf_counter()-start
        meta=json.loads(generated.stdout)
        size=[source.stat().st_size,candidate.stat().st_size]
        assert size==[20*n+17]*2 and meta["rows"]==n and meta["seed"]==a.seed
        hashes=[sha(source),sha(candidate)]
        start_oracle=time.perf_counter()
        proof=json.loads(subprocess.run([str(oracle),str(n),str(source),str(candidate)],check=True,capture_output=True,text=True).stdout)
        oracle_seconds=time.perf_counter()-start_oracle
        assert proof=={"source_rows":n,"candidate_rows":n,"candidate_descents":meta["adjacent_descents"],"changed":1}
        print("generated",meta,"hashes",hashes,"seconds",generation,flush=True)
        response=subprocess.run([str(verifier),str(source),str(candidate),str(d)],
            capture_output=True,text=True)
        print(response.returncode,response.stdout,response.stderr,flush=True)
        result=json.loads(response.stdout)
        assert response.returncode==1 and result["status"]=="FAIL"
        assert result["source_rows"]==result["candidate_rows"]==result["matched_rows"]==n
        assert result["changed_rows"]==1 and result["missing_rows"]==result["added_rows"]==0
        assert [result["source_sha256"],result["candidate_sha256"]]==hashes
        assert [sha(source),sha(candidate)]==hashes
        assert set(d.iterdir())=={source,candidate}, "unexpected spill leftover"
        evidence={"scope":"Seeded Fisher-Yates synthetic literal CSV; fixed narrow schema; one changed row. Generator memory separate from verifier RSS; not production or competitor comparison.",
                  "platform":platform.platform(),"python":platform.python_version(),
                  "generator":meta,"generation_seconds":generation,"independent_oracle":proof,"oracle_seconds":oracle_seconds,"soft_fd_limit":soft,
                  "free_bytes_before_generation":free,"input_bytes":size,"independent_sha256":hashes,
                  "input_unchanged":True,"spill_clean":True,"result":result,
                  "source_sha256":{f:sha(ROOT/f) for f in ("make_uniform_fixture.cpp","uniform_massive_audit.py","verify_uniform_fixture.cpp","native_partition_prototype.cpp")},
                  "binary_sha256":{f.name:sha(f) for f in (gen,verifier,oracle)}}
    a.output.write_text(json.dumps(evidence,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
