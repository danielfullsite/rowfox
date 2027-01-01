"""Compare the PyPI 0.7.4 native build with actual Polars 2.2/DataComPy 1.3.

Correctness cases use independent strict CSV preflight and exact decimal
canonicalization for configured adapters. Large NOAA-derived ASCII data tests
native Polars CSV parsing (the input fixture has no ragged/missing cells).
Native general CSV handling claims are deliberately not made for Polars.
"""
import csv,hashlib,json,os,platform,statistics,tempfile,time
from pathlib import Path
import polars as pl
from datacompy import PolarsCompare
import datacompy
from rowfox import __version__
from rowfox.gate import gate,_scan
from rowfox.core import InvalidInput
from lab.competitive import suite,norm,PolicyInvalid
from lab.duckdb_duel import fixtures,db_gate
from lab.real_world import KEY,NUM
assert _scan is not None, "must use compiled public source"
def file_hash(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def headers(p,key,numeric):
    with open(p,encoding='utf-8-sig',newline='') as f:h=next(csv.reader(f,strict=True),[])
    if not h or len(h)!=len(set(h)) or any(not c.strip() for c in h) or key not in h or any(c not in h for c in numeric):raise PolicyInvalid("header")
    return h
def strict(p,key,numeric):
    h=headers(p,key,numeric);idx=h.index(key);nidx=[h.index(x) for x in numeric]
    seen=set();rows=[]
    with open(p,encoding='utf-8-sig',newline='') as f:
        r=csv.reader(f,strict=True);next(r)
        for row in r:
            if len(row)!=len(h) or not row[idx].strip() or row[idx] in seen:raise PolicyInvalid("row/key")
            seen.add(row[idx])
            for j in nidx:row[j]=norm(row[j])
            rows.append(row)
    if not rows:raise PolicyInvalid("empty")
    return pl.DataFrame(rows,schema=[(x,pl.String) for x in h],orient='row')
def canonical(col):
    x=pl.col(col); unsigned=x.str.strip_chars_start("+-")
    parts=unsigned.str.split_exact(".",1)
    whole=parts.struct.field("field_0").str.strip_chars_start("0")
    frac=parts.struct.field("field_1").fill_null("").str.strip_chars_end("0")
    nz=(whole!="")|(frac!="")
    return pl.when(x.str.contains(r"^[+-]?[0-9]{1,60}(\.[0-9]{1,30})?$")).then(
        pl.concat_str([pl.when(x.str.starts_with("-")&nz).then(pl.lit("-")).otherwise(pl.lit("")),
                       pl.when(whole=="").then(pl.lit("0")).otherwise(whole),
                       pl.when(frac=="").then(pl.lit("")).otherwise(pl.concat_str([pl.lit("."),frac]))])
    ).otherwise(None).alias(col)
def native_load(p,key,numeric,range_only=False):
    h=headers(p,key,numeric)
    f=pl.read_csv(p,infer_schema=False,empty_string_is_null=False,raise_if_empty=True)
    if f.columns!=h or not f.height:raise PolicyInvalid("schema")
    if f.select(pl.col(key).str.strip_chars().eq("").any()).item() or f[key].n_unique()!=f.height:raise PolicyInvalid("keys")
    if range_only:
        # Narrower DECIMAL(38,12) route, matching the timed DuckDB domain.
        f=f.with_columns([pl.when(pl.col(c).str.contains(r"^[+-]?[0-9]{1,26}(\.[0-9]{1,12})?$"))
            .then(pl.col(c).cast(pl.Decimal(38,12),strict=False)).otherwise(None).alias(c) for c in numeric])
    else:f=f.with_columns([canonical(c) for c in numeric])
    if any(f.null_count().row(0)):raise PolicyInvalid("null or invalid")
    return f
def counts(a,b,key,fa,fb,method):
    common=[c for c in fa.columns if c in fb.columns and c!=key]
    schema=set(fa.columns)!=set(fb.columns)
    l,r=fa.height,fb.height
    if method=="polars":
        left=fa.select([pl.col(key).alias("key_a"),*[pl.col(c).alias(f"a{i}") for i,c in enumerate(common)]])
        right=fb.select([pl.col(key).alias("key_b"),*[pl.col(c).alias(f"b{i}") for i,c in enumerate(common)]])
        j=left.join(right,left_on="key_a",right_on="key_b",how="full",coalesce=False)
        both=pl.col("key_a").is_not_null()&pl.col("key_b").is_not_null()
        changes=pl.any_horizontal([pl.col(f"a{i}").ne_missing(pl.col(f"b{i}")) for i in range(len(common))]) if common else pl.lit(False)
        matched,changed=j.select(both.sum().alias("matched"),(both&changes).sum().alias("changed")).row(0)
    else:
        c=PolarsCompare(fa,fb,join_columns=key,abs_tol=0,rel_tol=0,cast_column_names_lower=False)
        matched=c.intersect_rows.height;changed=matched-c.count_matching_rows()
    return {'status':'PASS' if l==r==matched and not changed and not schema else 'FAIL','matched_rows':matched,'changed_rows':changed,'source_rows':l,'candidate_rows':r,'missing_rows':l-matched,'added_rows':r-matched,'columns_changed':schema,'source_sha256':file_hash(a),'candidate_sha256':file_hash(b)}
def safe(fn,*args):
    try:return fn(*args)
    except (InvalidInput,PolicyInvalid,csv.Error,UnicodeError,pl.exceptions.PolarsError):return {'status':'INVALID'}
    except Exception as e:return {'status':'ERROR','reason':type(e).__name__+': '+str(e)[:160]}
def fox(a,b,k,n):return gate(a,b,k,n,engine="auto")
def adapter(a,b,k,n,method,loader):
    return counts(a,b,k,loader(a,k,n),loader(b,k,n),method)
def accuracy():
    out=[]
    for case,want,a,b,k,n in suite():
        res={"rowfox":safe(fox,a,b,k,n),"polars_strict":safe(adapter,a,b,k,n,"polars",strict),"datacompy_polars_strict":safe(adapter,a,b,k,n,"datacompy",strict)}
        out.append({"case":case,"expected":want,**{label:r["status"] for label,r in res.items()}, "errors":{label:r["reason"] for label,r in res.items() if "reason" in r}})
    return out
def bench(n,runs=3):
    with tempfile.TemporaryDirectory() as td:
        a,b=fixtures(Path(td),n,'random')
        expected={'status':'FAIL','matched_rows':n,'changed_rows':1,'source_rows':n,'candidate_rows':n,'missing_rows':0,'added_rows':0,'columns_changed':False,'source_sha256':file_hash(a),'candidate_sha256':file_hash(b)}
        methods={"rowfox_native":lambda:fox(a,b,KEY,NUM),"polars_exact":lambda:adapter(a,b,KEY,NUM,"polars",native_load),"polars_decimal38":lambda:adapter(a,b,KEY,NUM,"polars",lambda p,k,n:native_load(p,k,n,True)),"datacompy_polars":lambda:adapter(a,b,KEY,NUM,"datacompy",native_load),"duckdb_4_threads":lambda:db_gate(a,b,KEY,NUM,"range")}
        timestamps={k:[] for k in methods};engine=None;order=list(methods)
        for run in range(runs+1):
            for k in order[run%len(order):]+order[:run%len(order)]:
                t=time.perf_counter();r=methods[k]();dt=(time.perf_counter()-t)*1000
                assert all(r.get(x)==v for x,v in expected.items()),(k,r,expected)
                if k=="rowfox_native":engine=r["engine"];assert engine=="native"
                print(n,run,k,round(dt,2),flush=True)
                if run:timestamps[k].append(round(dt,3))
        return {"rows_per_file":n,"bytes_per_file":[a.stat().st_size,b.stat().st_size],"engine":engine,"expected":expected,"samples_ms":timestamps,"median_ms":{k:statistics.median(v) for k,v in timestamps.items()}}
if __name__=='__main__':
    import sys
    if len(sys.argv)>1 and sys.argv[1]=='accuracy':print(json.dumps(accuracy(),indent=2))
    else:
        result={"versions":{"rowfox":__version__,"polars":pl.__version__,"datacompy":datacompy.__version__,"duckdb":__import__('duckdb').__version__},"python":platform.python_version(),"polars_threads":pl.thread_pool_size(),"records":accuracy(),"timing":[bench(int(n)) for n in sys.argv[1:]]}
        Path('polars-duel-results.json').write_text(json.dumps(result,indent=2))
