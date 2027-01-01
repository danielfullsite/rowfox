"""Reproduce the warm-process file gate benchmark. No network or production data."""
import argparse
import hashlib
import json
import platform
import statistics
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from lab import real_world as lab
from rowfox.gate import gate

GRID_SHA = "c02a6eb70a7a78efebe5adf3ade626eb75390e170bb8b3f36136a2c28f5326a0"


def generate(folder, kind, grid):
    a, b = folder/"source.csv", folder/"candidate.csv"
    if kind == 45000:
        from lab.competitive import generate_scale
        a,b=generate_scale(folder,kind,"repeated")
        rows=kind
        numeric=lab.NUM
        expected="FAIL"
    elif kind == "grid":
        data = grid.read_bytes()
        if hashlib.sha256(data).hexdigest() != GRID_SHA:
            raise ValueError("Expected the pinned egm96_15.gtx file")
        lat, lon, dy, dx, h, w = struct.unpack(">ddddii",data[:40])
        rows = h*w
        numeric = ["height"]
        with a.open("w", encoding="ascii", newline="") as out:
            out.write("cell,height,band\n")
            for i,(value,) in enumerate(struct.iter_unpack(">f",data[40:])):
                out.write(f"{i:08d},{value:.9f},{i//w}\n")
        # Reverse order, change the last point in key order.
        with a.open("rb") as f, b.open("wb") as out:
            out.write(next(f))
            lines=list(f)
            if len(lines)!=rows:
                raise ValueError("Grid dimensions differ")
            fields=lines[-1].split(b",")
            fields[1]=b"999.0"
            lines[-1]=b",".join(fields)
            out.writelines(reversed(lines))
        expected = "FAIL"
    else:
        rows = int(kind)
        numeric = ["precipitation","temp_max","temp_min","wind"]
        with lab.SOURCE.open() as f:
            header=next(f)
            records=f.readlines()
        with a.open("w",newline="") as source,b.open("w",newline="") as candidate:
            source.write(header);candidate.write(header)
            for i in range(rows):
                line = f"{i//len(records):06d}-"+records[i%len(records)]
                source.write(line)
                if i%100==0:
                    fields=line.split(",")
                    fields[1]+="00"
                    line=",".join(fields)
                candidate.write(line)
        expected="PASS"
    return dict(rows=rows, key="cell" if kind=="grid" else "date",numeric=numeric,
                expected=expected,bytes=[p.stat().st_size for p in (a,b)],
                sha256=[hashlib.sha256(p.read_bytes()).hexdigest() for p in (a,b)])


def measure(folder,method,runs):
    import resource
    spec=json.loads((folder/"spec.json").read_text())
    a,b=folder/"source.csv",folder/"candidate.csv"
    if method=="pandas":
        import pandas as pd
        from lab.competitive import pandas_exact
        check=lambda:pandas_exact(a,b,spec["key"],spec["numeric"])
        version=pd.__version__
    else:
        from rowfox import __version__ as version
        def check():
            r=gate(a,b,spec["key"],spec["numeric"],engine="native")
            if r["changed_rows"]!=int(spec["expected"]=="FAIL") or r["matched_rows"]!=spec["rows"]:
                raise RuntimeError(r)
            return r["status"]
    times=[]
    for _ in range(runs+1):
        start=time.perf_counter_ns()
        result=check()
        ms=(time.perf_counter_ns()-start)/1e6
        if result!=spec["expected"]:
            raise RuntimeError((method,result,spec))
        times.append(round(ms,3))
    return dict(version=version,decision=result,warmup_ms=times[0],samples_ms=times[1:],
                median_ms=statistics.median(times[1:]),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--grid",type=Path)
    p.add_argument("--sizes",type=int,nargs="*",default=[45000,2000000])
    p.add_argument("--runs",type=int,default=3)
    p.add_argument("--worker",choices=["native","pandas"])
    p.add_argument("--folder",type=Path)
    args=p.parse_args()
    if args.worker:
        print(json.dumps(measure(args.folder,args.worker,args.runs)))
        return
    if args.runs<1 or any(n<1 or n>10000000 for n in args.sizes):
        p.error("Choose positive runs and sizes of 1 to 10M")
    for i,kind in enumerate([*args.sizes]+(["grid"] if args.grid else [])):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            spec=generate(folder,kind,args.grid)
            (folder/"spec.json").write_text(json.dumps(spec))
            spec.update(dataset="EGM96" if kind=="grid" else "NOAA-derived",
                        python=platform.python_version(),platform=platform.platform())
            for method in (["native","pandas"] if i%2==0 else ["pandas","native"]):
                cmd=[sys.executable,"-m","lab.scale","--worker",method,"--folder",d,"--runs",str(args.runs)]
                spec[method]=json.loads(subprocess.check_output(cmd))
                print(kind,method,spec[method],file=sys.stderr,flush=True)
            print(json.dumps(spec),flush=True)

if __name__=="__main__":
    main()
