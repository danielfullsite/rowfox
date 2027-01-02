"""Measure offline uvx launch with new cache and then cached first failure."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("original_dir","candidate_dir","fixtures","output"):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    result=[]
    for label,wh in (("original",args.original_dir.resolve()),("candidate",args.candidate_dir.resolve())):
        for n in range(3):
            with tempfile.TemporaryDirectory() as tmp:
                cmd=["uvx","--offline","--no-index","--find-links",str(wh),"--cache-dir",tmp,"--python",sys.executable,"--from","rowfox==0.7.8","rowfox"]
                a=time.perf_counter()
                p=subprocess.run(cmd+["demo"],capture_output=True)
                d=time.perf_counter()-a
                assert p.returncode==0 and b"changed candidate bytes rejected: True" in p.stdout,(p.returncode,p.stderr)
                a=time.perf_counter()
                p=subprocess.run(cmd+["compare",str(args.fixtures.resolve()/"approved.csv"),str(args.fixtures.resolve()/"same-total-swap.csv"),"--key","store","--key","invoice","--numeric","amount","--json"],capture_output=True)
                c=time.perf_counter()-a
                assert p.returncode==1 and json.loads(p.stdout)["status"]=="FAIL",(p.returncode,p.stderr)
                result.append(dict(wheel=label,trial=n+1,cold_demo_s=round(d,6),cached_compare_s=round(c,6)))
    args.output.write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":
    main()
