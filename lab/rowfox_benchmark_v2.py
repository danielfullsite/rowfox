"""Equivalent controlled full-report benchmarks with native relational adapters.

No installation or network calls. Explicit schemas are part of the controlled
flat-string input contract, not a claim of general Rowfox validation equivalence.
"""
import argparse
import importlib
import importlib.metadata
import io
import json
import platform
import tempfile
import time
from pathlib import Path

from lab import rowfox_benchmark as v1
from rowfox import core

REQUIRED = ("orjson", "duckdb", "polars")


def project(rows, fields, na, nb, ah, bh):
    """Project relational differences to the same ordered, bounded report."""
    missing, added, changed = [], [], []
    for row in rows:
        ak, bk, *cells = row
        if ak is None:
            added.append(bk)
        elif bk is None:
            missing.append(ak)
        else:
            changed.append((ak, cells))
    findings = []
    total = 0

    def emit(item):
        nonlocal total
        total += 1
        if len(findings) < v1.CAP:
            findings.append(item)

    for key in sorted(missing):
        emit({"code":"MISSING_ROW","row":key})
    for key in sorted(added):
        emit({"code":"ADDED_ROW","row":key})
    for key, cells in sorted(changed):
        for i, field in enumerate(fields):
            a, b = cells[2*i:2*i+2]
            if a != b:
                emit({"code":"CHANGED_CELL","row":key,"field":field,
                      "expected":a,"actual":b})
    out = {"schema":"reportrift.compare.v1","status":"FAIL" if total else "PASS",
           "source_sha256":ah,"candidate_sha256":bh,"source_rows":na,"candidate_rows":nb,
           "matched_rows":na-len(missing),"missing_rows":len(missing),"added_rows":len(added),
           "changed_rows":len(changed),"findings":findings,"totals":[],"tolerance":"0","scope":v1.SCOPE}
    if total > len(findings):
        out.update(findings_total=total,findings_truncated=True)
    return out


def polars_frame(pl, raw, fmt, header):
    schema = {c: pl.String for c in header}
    if fmt == ".csv":
        frame = pl.read_csv(io.BytesIO(raw),schema=schema,missing_utf8_is_empty_string=True)
    else:
        frame = pl.read_json(io.BytesIO(raw),schema=schema)
    return frame


def polars_report(a,b,key,header,pl):
    fields = [f for f in header if f!=key]
    raw_a, raw_b = a.read_bytes(), b.read_bytes()
    frames = []
    for prefix, raw, path in (("a",raw_a,a),("b",raw_b,b)):
        frame = polars_frame(pl,raw,path.suffix,header)
        k = pl.col(key)
        if frame.select(k.is_null().any() | (k.str.strip_chars()=="").any() |
                        (k.n_unique()!=pl.len())).item():
            return {"status":"INVALID"}
        frames.append(frame.select([pl.col(c).alias(prefix+str(i)) for i,c in enumerate([key]+fields)]))
    left,right=frames
    joined=left.join(right,left_on="a0",right_on="b0",how="full",coalesce=False)
    diff=pl.any_horizontal([pl.col(f"a{i}")!=pl.col(f"b{i}") for i in range(1,len(fields)+1)])
    rows=joined.filter(pl.col("a0").is_null()|pl.col("b0").is_null()|diff).select(
        ["a0","b0"]+[x for i in range(1,len(fields)+1) for x in (f"a{i}",f"b{i}")]).rows()
    return project(rows,fields,left.height,right.height,v1.sha(raw_a),v1.sha(raw_b))


def quoted(name):
    return '"' + name.replace('"','""') + '"'


def duck_relation(con,path,header):
    columns={c:"VARCHAR" for c in header}
    if path.suffix==".csv":
        return con.read_csv(str(path),header=True,columns=columns,auto_detect=False,
                            delimiter=",",quotechar='"',escapechar='"',force_not_null=header)
    return con.read_json(str(path),columns=columns,format="array")


def duckdb_report(a,b,key,header,con):
    fields=[f for f in header if f!=key]
    ah,bh=v1.sha(a.read_bytes()),v1.sha(b.read_bytes())
    try:
        for name,path in (("rf_a",a),("rf_b",b)):
            # Explicit small materialized tables avoid repeated CSV/JSON parsing
            # for the uniqueness and join queries. Setup/cleanup are timed.
            duck_relation(con,path,header).create(name)
        qk=quoted(key)
        ns=[]
        for name in ("rf_a","rf_b"):
            count,unique,blank=con.execute(
                f"SELECT count(*), count(DISTINCT {qk}), count(*) FILTER (WHERE {qk} IS NULL OR trim({qk})='') FROM {name}").fetchone()
            if count!=unique or blank:
                return {"status":"INVALID"}
            ns.append(count)
        cols=[f"a.{qk}",f"b.{qk}"]+[x for f in fields for x in (f"a.{quoted(f)}",f"b.{quoted(f)}")]
        predicates=[f"a.{qk} IS NULL",f"b.{qk} IS NULL"]+[f"a.{quoted(f)} IS DISTINCT FROM b.{quoted(f)}" for f in fields]
        rows=con.execute(f"SELECT {','.join(cols)} FROM rf_a a FULL OUTER JOIN rf_b b ON a.{qk}=b.{qk} WHERE {' OR '.join(predicates)}").fetchall()
        return project(rows,fields,*ns,ah,bh)
    finally:
        con.execute("DROP TABLE IF EXISTS rf_a")
        con.execute("DROP TABLE IF EXISTS rf_b")


def run(fixtures,trials):
    if trials<3:
        raise ValueError("At least three trials")
    modules={name:importlib.import_module(name) for name in REQUIRED}
    con=modules["duckdb"].connect(":memory:",config={"threads":1})
    root=Path(core.__file__).parent
    result={"schema":"rowfox-benchmark-v0.2","environment":{"python":platform.python_version(),
            "platform":platform.platform(),"machine":platform.machine(),
            "native_available":core._text_table is not None,
            "dependencies":{name:importlib.metadata.version(name) for name in REQUIRED},
            "polars_threads":modules["polars"].thread_pool_size(),"duckdb_threads":1,
            "source_fingerprints":{f.name:v1.sha(f.read_bytes()) for f in root.iterdir()
              if f.name in ("core.py","text_tables.hpp","_scan.cpp") or
                 (f.name.startswith("_scan.") and f.suffix in (".so",".pyd"))}},
            "protocol":"Same v0.1 fixtures, warm process, rotated order, full report object including SHA256 and capped exact diagnostics; DuckDB reads named paths plus hashes and materializes typed tables, Polars reads bytes and joins typed frames, orjson parses bytes and uses Python report projection. Known flat-string schema and duplicate keys only. No general validation equivalence, no serialization, no count-only ranking.",
            "trials":trials,"cases":[]}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for name,key,digest in v1.DATASETS:
                left=v1.load(fixtures,name,key,digest)
                header=list(left[0])
                for fmt in ("csv","json"):
                    a,b=(Path(tmp)/(x+"."+fmt) for x in ("source","candidate"))
                    v1.write(a,left)
                    for order in ("ordered","shuffled"):
                        for scenario in v1.SCENARIOS:
                            right=v1.mutate(left,key,scenario,order)
                            v1.write(b,right)
                            ah,bh=v1.sha(a.read_bytes()),v1.sha(b.read_bytes())
                            expected=({"status":"INVALID"} if scenario=="duplicate-key" else
                                      v1.report(left,right,key,header,ah,bh))
                            methods={"rowfox-default":lambda:v1.rowfox(a,b,key),
                                     "rowfox-portable":lambda:v1.rowfox(a,b,key,True),
                                     "polars-relational":lambda:polars_report(a,b,key,header,modules["polars"]),
                                     "duckdb-relational":lambda:duckdb_report(a,b,key,header,con)}
                            if fmt=="json" and scenario!="duplicate-key":
                                methods["orjson-adapter"]=lambda:v1.adapter(a,b,key,header,"orjson",modules)
                            samples={m:[] for m in methods};errors={};keys=list(methods)
                            for i in range(-1,trials):
                                offset=i%len(keys)
                                for m in keys[offset:]+keys[:offset]:
                                    if m in errors:continue
                                    start=time.perf_counter_ns()
                                    try:
                                        actual=methods[m]()
                                        elapsed=(time.perf_counter_ns()-start)/1e6
                                        if actual!=expected:errors[m]="full report mismatch"
                                        elif i>=0:samples[m].append(elapsed)
                                    except Exception as exc:
                                        errors[m]=type(exc).__name__+": "+str(exc)[:200]
                            observations={m:({"status":"FAIL","error":errors[m]} if m in errors else
                                             {"status":"PASS",**v1.summary(samples[m])}) for m in keys}
                            result["cases"].append({"id":"/".join((name,fmt,order,scenario)),
                                "fixture_sha256":digest,"source_sha256":ah,"candidate_sha256":bh,
                                "source_rows":len(left),"candidate_rows":len(right),"expected_status":expected["status"],
                                "report_sha256":v1.sha(json.dumps(expected,sort_keys=True,ensure_ascii=False).encode()),
                                "observations":observations})
                print(name,"complete",flush=True)
    finally:
        con.close()
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fixtures",type=Path,required=True)
    p.add_argument("--trials",type=int,default=7)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();r=run(a.fixtures,a.trials)
    a.output.write_text(json.dumps(r,indent=2)+"\n",encoding="utf8")
    failures=[(c["id"],m,v["error"]) for c in r["cases"] for m,v in c["observations"].items() if v["status"]!="PASS"]
    print(len(r["cases"]),"cases;",len(failures),"failures",failures[:8],flush=True)
    if failures:raise SystemExit(1)


if __name__=="__main__":
    main()
