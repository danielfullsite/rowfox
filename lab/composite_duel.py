"""Composite-key CSV gate benchmark. Real NOAA source rows, seeded injected fault."""
import csv,hashlib,json,os,platform,random,statistics,tempfile,time
from pathlib import Path
import polars as pl
import duckdb,datacompy
from datacompy import PolarsCompare
from rowfox.gate import gate,_scan
from rowfox.core import InvalidInput
from lab.real_world import SOURCE,NUM
from lab.polars_duel import canonical
KEYS=["store","invoice"]
def digest(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def fixture(root,n):
    raw=SOURCE.read_text().splitlines()
    header="store,invoice,"+raw[0]
    rows=raw[1:]
    a,b=root/"source.csv",root/"candidate.csv"
    order=list(range(n));random.Random(721).shuffle(order)
    def line(i,change=False):
        vals=rows[i%len(rows)].split(",")
        if change and i==n//2:vals[1]="999.0"
        return f"S{i%128:03d},{i//128:08d},"+",".join(vals)+"\n"
    with a.open("w") as f:
        f.write(header+"\n")
        for i in range(n):f.write(line(i))
    with b.open("w") as f:
        f.write(header+"\n")
        for i in order:f.write(line(i,True))
    return a,b
def outcome(a,b,method):
    try:return gate(a,b,KEYS,NUM,engine=method)
    except InvalidInput as e:return {"status":"INVALID","reason":str(e)}
def load(p,range_only):
    with p.open(newline="",encoding="utf-8-sig") as f:h=next(csv.reader(f,strict=True))
    assert len(h)==len(set(h)) and set(KEYS+NUM)<=set(h)
    d=pl.read_csv(p,infer_schema=False,empty_string_is_null=False)
    assert d.columns==h and d.height
    assert d.select(pl.struct(KEYS).n_unique()).item()==d.height
    assert not d.select(pl.any_horizontal([pl.col(k).str.strip_chars().eq("") for k in KEYS]).any()).item()
    if range_only:
        d=d.with_columns([pl.when(pl.col(c).str.contains(r"^[+-]?[0-9]{1,26}(\.[0-9]{1,12})?$"))
            .then(pl.col(c).cast(pl.Decimal(38,12),strict=False)).otherwise(None).alias(c) for c in NUM])
    else:d=d.with_columns([canonical(c) for c in NUM])
    assert not any(d.null_count().row(0))
    return d
def result(a,b,l,r,matched,changed,schema):
    return {"status":"PASS" if l==r==matched and not changed and not schema else "FAIL",
            "source_rows":l,"candidate_rows":r,"matched_rows":matched,"changed_rows":changed,
            "missing_rows":l-matched,"added_rows":r-matched,"columns_changed":schema,
            "source_sha256":digest(a),"candidate_sha256":digest(b)}
def polar(a,b,dc=False):
    l,r=load(a,not dc),load(b,not dc)
    schema=set(l.columns)!=set(r.columns);cols=[x for x in l.columns if x in r.columns and x not in KEYS]
    if dc:
        c=PolarsCompare(l,r,join_columns=KEYS,abs_tol=0,rel_tol=0,cast_column_names_lower=False)
        matched=c.intersect_rows.height;changed=matched-c.count_matching_rows()
    else:
        left=l.select([*[pl.col(k).alias("ka"+str(i)) for i,k in enumerate(KEYS)],*[pl.col(c).alias("la"+str(i)) for i,c in enumerate(cols)]])
        right=r.select([*[pl.col(k).alias("kb"+str(i)) for i,k in enumerate(KEYS)],*[pl.col(c).alias("rb"+str(i)) for i,c in enumerate(cols)]])
        j=left.join(right,left_on=["ka0","ka1"],right_on=["kb0","kb1"],how="full",coalesce=False)
        both=pl.col("ka0").is_not_null()&pl.col("kb0").is_not_null()
        diff=pl.any_horizontal([pl.col("la"+str(i)).ne_missing(pl.col("rb"+str(i))) for i in range(len(cols))])
        matched,changed=j.select(both.sum().alias("matched"),(both&diff).sum().alias("changed")).row(0)
    return result(a,b,l.height,r.height,matched,changed,schema)
def dq(s):return '"'+s.replace('"','""')+'"'
def sq(s):return "'"+s.replace("'","''")+"'"
def duck(a,b):
    with a.open(newline="") as f:ha=next(csv.reader(f))
    with b.open(newline="") as f:hb=next(csv.reader(f))
    assert len(set(ha))==len(ha) and len(set(hb))==len(hb) and set(KEYS+NUM)<=set(ha) and set(KEYS+NUM)<=set(hb)
    with duckdb.connect(":memory:") as cx:
        cx.execute("SET threads=4")
        for label,p,h in (("a",a,ha),("b",b,hb)):
            schema="{"+",".join(sq(c)+":'VARCHAR'" for c in h)+"}";force="["+",".join(sq(c) for c in h)+"]";fields=[]
            for c in h:
                col=dq(c)
                v=f"CASE WHEN regexp_full_match({col},'[+-]?[0-9]{{1,26}}(\\.[0-9]{{1,12}})?') THEN try_cast({col} AS DECIMAL(38,12)) ELSE NULL END" if c in NUM else col
                fields.append(v+" AS "+col)
            cx.execute("CREATE TEMP TABLE "+label+" AS SELECT "+",".join(fields)+f" FROM read_csv(?,auto_detect=false,columns={schema},header=true,delim=',',quote='\"',escape='\"',strict_mode=true,nullstr='',force_not_null={force},ignore_errors=false)",[str(p)])
            n,k,bad=cx.execute("SELECT count(*),count(DISTINCT (store,invoice)),count(*) FILTER(WHERE trim(store)='' OR trim(invoice)='' OR store IS NULL OR invoice IS NULL"+"".join(f" OR {dq(c)} IS NULL" for c in NUM)+") FROM "+label).fetchone()
            assert n and n==k and not bad
        cols=[c for c in ha if c in hb and c not in KEYS]
        diff=" OR ".join(f"a.{dq(c)} IS DISTINCT FROM b.{dq(c)}" for c in cols)
        n,m,matched,changed=cx.execute(f"SELECT count(a.store),count(b.store),count(*) FILTER(WHERE a.store IS NOT NULL AND b.store IS NOT NULL),count(*) FILTER(WHERE a.store IS NOT NULL AND b.store IS NOT NULL AND ({diff})) FROM a FULL OUTER JOIN b ON a.store=b.store AND a.invoice=b.invoice").fetchone()
    return result(a,b,n,m,matched,changed,set(ha)!=set(hb))
def bench(n,runs=3):
    with tempfile.TemporaryDirectory() as td:
        a,b=fixture(Path(td),n)
        expected=result(a,b,n,n,n,1,False)
        methods={"candidate_native":lambda:outcome(a,b,"native"),"portable_0.7.4":lambda:outcome(a,b,"python"),"polars_decimal38":lambda:polar(a,b),"datacompy_polars":lambda:polar(a,b,True),"duckdb_4_threads":lambda:duck(a,b)}
        # The old portable method has an explicitly documented 8M cell cap.
        old_status=outcome(a,b,"python")
        if old_status["status"]=="INVALID":
            assert n*8>8_000_000 and "8 million cells" in old_status["reason"]
            del methods["portable_0.7.4"]
        samples={k:[] for k in methods};order=list(methods)
        for run in range(runs+1):
            for k in order[run%len(order):]+order[:run%len(order)]:
                t=time.perf_counter();r=methods[k]();dt=(time.perf_counter()-t)*1000
                assert all(r.get(x)==v for x,v in expected.items()),(k,r,expected)
                print(n,run,k,round(dt,2),flush=True)
                if run:samples[k].append(round(dt,3))
        return {"rows_per_file":n,"columns":8,"key_columns":KEYS,"bytes_per_file":[a.stat().st_size,b.stat().st_size],"expected":expected,"previous_portable_status":old_status["status"],"previous_portable_reason":old_status.get("reason"),"samples_ms":samples,"median_ms":{k:statistics.median(v) for k,v in samples.items()}}
if __name__=="__main__":
    import sys
    assert _scan and hasattr(_scan,"run_multi")
    out={"candidate":"local native composite scanner; unreleased","python":platform.python_version(),"polars":pl.__version__,"data_comparison":datacompy.__version__,"duckdb":duckdb.__version__,"polars_threads":pl.thread_pool_size(),"timing":[bench(int(n)) for n in sys.argv[1:]]}
    Path("lab/composite-duel-results.json").write_text(json.dumps(out,indent=2)+"\n")
