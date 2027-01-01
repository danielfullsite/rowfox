"""Disordered simple-quoted CSV with UTF-8 value fields, one injected fault."""
import csv,json,random,statistics,tempfile,time,platform
from pathlib import Path
from rowfox.gate import gate,_scan
from rowfox.core import InvalidInput
from lab.polars_duel import adapter,native_load
from lab.duckdb_duel import db_gate,file_hash
from lab.real_world import SOURCE,KEY,NUM
import polars,datacompy,duckdb

def files(root,n):
    raw=SOURCE.read_text().splitlines();header=raw[0];data=raw[1:];a,b=root/"a.csv",root/"b.csv"
    order=list(range(n));random.Random(721).shuffle(order)
    def line(i,change=False):
        r=data[i%len(data)].split(",");r[0]=f"{i:08d}-"+r[0]
        if change and i==n//2:r[1]="999.0"
        r[-1]='"'+r[-1]+'–é, café 🙂"'
        return ",".join(r)+"\n"
    with a.open("w",encoding="utf-8") as f:
        f.write(header+"\n")
        for i in range(n):f.write(line(i))
    with b.open("w",encoding="utf-8") as f:
        f.write(header+"\n")
        for i in order:f.write(line(i,True))
    return a,b
def result(a,b,engine):
    try:return gate(a,b,KEY,NUM,engine=engine)
    except InvalidInput as e:return {"status":"INVALID","reason":str(e)}
def bench(n,runs=3):
    with tempfile.TemporaryDirectory() as td:
        a,b=files(Path(td),n)
        expected={"status":"FAIL","source_rows":n,"candidate_rows":n,"matched_rows":n,"changed_rows":1,"missing_rows":0,"added_rows":0,"columns_changed":False,"source_sha256":file_hash(a),"candidate_sha256":file_hash(b)}
        old=result(a,b,"python")
        m={"candidate_native":lambda:result(a,b,"native"),"polars_decimal38":lambda:adapter(a,b,KEY,NUM,"polars",lambda p,k,n:native_load(p,k,n,True)),"datacompy_polars":lambda:adapter(a,b,KEY,NUM,"datacompy",native_load),"duckdb_4_threads":lambda:db_gate(a,b,KEY,NUM,"range")}
        if old["status"]!="INVALID":m["portable_0.7.4"]=lambda:result(a,b,"python")
        else: assert n*6>8_000_000 and "8 million cells" in old["reason"]
        order=list(m);times={k:[] for k in order}
        for run in range(runs+1):
            for k in order[run%len(order):]+order[:run%len(order)]:
                t=time.perf_counter();r=m[k]();ms=1000*(time.perf_counter()-t)
                assert all(r.get(x)==v for x,v in expected.items()),(k,r,expected)
                print(n,run,k,round(ms,3),flush=True)
                if run:times[k].append(round(ms,3))
        return {"rows_per_file":n,"columns":6,"bytes_per_file":[a.stat().st_size,b.stat().st_size],"expected":expected,"previous_portable_status":old["status"],"previous_portable_reason":old.get("reason"),"samples_ms":times,"median_ms":{k:statistics.median(v) for k,v in times.items()}}
if __name__=="__main__":
    import sys
    assert _scan and hasattr(_scan,"run_multi")
    x={"candidate":"unreleased indexed-text scanner","python":platform.python_version(),"polars":polars.__version__,"datacompy":datacompy.__version__,"duckdb":duckdb.__version__,"polars_threads":polars.thread_pool_size(),"timing":[bench(int(n)) for n in sys.argv[1:]]}
    Path("lab/indexed-text-duel-results.json").write_text(json.dumps(x,indent=2)+"\n")
