"""Bounded Arrow IPC full-report rival adapters, fixed file-workload schema.

All engines receive the identical verified partitioning stage. Native per-
partition join, uniqueness, numeric totals and difference selection, shared
cap/report synthesis. This is a comparable bounded adapter protocol, not
a claim that these are every rival's globally optimal configurations.
"""
from pathlib import Path
from decimal import Decimal,localcontext
import tempfile,time
from direct_arrow_v2 import split,read_partition,InvalidInput,Top,MAX_DISK,text
KEYS=["region","id"];NUM=["amount"];TOL=Decimal("1.00")
def polars_partition(a,b):
    import polars as pl
    x=pl.from_arrow(a).select(*KEYS,"amount","flag");y=pl.from_arrow(b).select(*KEYS,"amount","flag")
    for z in (x,y):
        if z.select(pl.struct(KEYS).n_unique()).item()!=z.height:raise InvalidInput("Duplicate row key")
    sa=x.select(pl.col("amount").sum()).item() or Decimal(0);sb=y.select(pl.col("amount").sum()).item() or Decimal(0)
    x=x.rename({"amount":"a_amount","flag":"a_flag"}).with_columns(pl.lit(True).alias("pa"))
    y=y.rename({"amount":"b_amount","flag":"b_flag"}).with_columns(pl.lit(True).alias("pb"))
    j=x.join(y,on=KEYS,how="full",coalesce=True).with_columns(pl.col("pa").is_null().alias("added"),pl.col("pb").is_null().alias("missing"))
    j=j.with_columns(((pl.col("a_amount")-pl.col("b_amount")).abs()>TOL).fill_null(False).alias("amount_changed"),pl.col("a_flag").ne_missing(pl.col("b_flag")).alias("flag_changed"))
    j=j.filter(pl.col("missing")|pl.col("added")|pl.col("amount_changed")|pl.col("flag_changed"))
    return sa,sb,j.select(*KEYS,"a_amount","b_amount","a_flag","b_flag","missing","added","amount_changed","flag_changed").to_dicts()

def pandas_partition(a,b):
    import pandas as pd
    x=a.select(KEYS+["amount","flag"]).to_pandas();y=b.select(KEYS+["amount","flag"]).to_pandas()
    if x.duplicated(KEYS).any() or y.duplicated(KEYS).any():raise InvalidInput("Duplicate row key")
    sa=x.amount.sum() if len(x) else Decimal(0);sb=y.amount.sum() if len(y) else Decimal(0)
    j=x.rename(columns={"amount":"a_amount","flag":"a_flag"}).merge(y.rename(columns={"amount":"b_amount","flag":"b_flag"}),on=KEYS,how="outer",indicator=True,validate="one_to_one",sort=False)
    j["missing"]=j["_merge"]=="left_only";j["added"]=j["_merge"]=="right_only"
    both=~(j["missing"]|j["added"])
    j["amount_changed"]=False;j["flag_changed"]=False
    j.loc[both,"amount_changed"]=(j.loc[both,"a_amount"]-j.loc[both,"b_amount"]).abs()>TOL
    l=j.loc[both,"a_flag"];r=j.loc[both,"b_flag"]
    j.loc[both,"flag_changed"]=(l.isna()!=r.isna())|(~l.isna()&~r.isna()&(l!=r))
    return sa,sb,j.loc[j["missing"]|j["added"]|j["amount_changed"]|j["flag_changed"],KEYS+["a_amount","b_amount","a_flag","b_flag","missing","added","amount_changed","flag_changed"]].to_dict("records")

def duckdb_partition(a,b,con):
    con.register("rf_a",a);con.register("rf_b",b)
    try:
        sums=[]
        for table in ("rf_a","rf_b"):
            n,unique,total=con.execute(f"SELECT count(*),count(DISTINCT (region,id)),sum(amount) FROM {table}").fetchone()
            if n!=unique:raise InvalidInput("Duplicate row key")
            sums.append(total or Decimal(0))
        q="""SELECT coalesce(a.region,b.region) region,coalesce(a.id,b.id) id,
            a.amount a_amount,b.amount b_amount,a.flag a_flag,b.flag b_flag,
            b.id IS NULL AS missing,a.id IS NULL AS added,
            coalesce(abs(a.amount-b.amount)>CAST(1.00 AS DECIMAL(24,2)),false) amount_changed,
            a.flag IS DISTINCT FROM b.flag AS flag_changed
            FROM rf_a a FULL OUTER JOIN rf_b b ON a.region=b.region AND a.id=b.id
            WHERE a.id IS NULL OR b.id IS NULL OR abs(a.amount-b.amount)>CAST(1.00 AS DECIMAL(24,2)) OR a.flag IS DISTINCT FROM b.flag"""
        res=con.execute(q);cols=[x[0] for x in res.description];return *sums,[dict(zip(cols,z)) for z in res.fetchall()]
    finally:con.unregister("rf_a");con.unregister("rf_b")

def verify_rival(source,candidate,*,method,scratch,buckets):
    if method not in ("polars","duckdb","pandas"):raise ValueError("Unknown adapter")
    start=time.monotonic()
    if method=="duckdb":
        import duckdb
        con=duckdb.connect(":memory:",config={"threads":1})
    else:con=None
    # This adapter benchmark is intentionally limited to the declared file
    # schema. Additional fields are not silently ignored.
    if source.schema.names!=["region","id","amount","flag","legacy"] or candidate.schema.names!=["new","flag","amount","id","region"]:raise InvalidInput("Benchmark schema changed")
    with tempfile.TemporaryDirectory(dir=scratch,prefix="rival-arrow-") as d:
        p=Path(d);ap,na,ah,ab=split(source,p,"a",KEYS,NUM,buckets,MAX_DISK);bp,nb,bh,bb=split(candidate,p,"b",KEYS,NUM,buckets,MAX_DISK-ab)
        t=time.monotonic();partition_seconds=t-start
        top=Top();top.total=2
        top.add((0,(),4),{"code":"MISSING_COLUMN","field":"legacy"});top.add((1,(),0),{"code":"ADDED_COLUMN","field":"new"})
        mc=ac=changed=0
        with localcontext() as ctx:
            ctx.prec=110;sa=sb=Decimal("0.00")
            for af,bf in zip(ap,bp):
                a,b=read_partition(af),read_partition(bf)
                if method=="polars":x,y,rows=polars_partition(a,b)
                elif method=="pandas":x,y,rows=pandas_partition(a,b)
                else:x,y,rows=duckdb_partition(a,b,con)
                sa+=x;sb+=y
                for r in rows:
                    k=(r["region"],str(r["id"]));disp=list(k)
                    if r["missing"]:
                        mc+=1;top.total+=1;top.add((2,k,0),{"code":"MISSING_ROW","row":disp});continue
                    if r["added"]:
                        ac+=1;top.total+=1;top.add((3,k,0),{"code":"ADDED_ROW","row":disp});continue
                    if r["amount_changed"] or r["flag_changed"]:changed+=1
                    for j,f in enumerate(("amount","flag"),start=2):
                        if r[f+"_changed"]:
                            v,w=r["a_"+f],r["b_"+f]
                            if method=="pandas" and f=="flag":
                                import pandas as pd
                                v=None if pd.isna(v) else v;w=None if pd.isna(w) else w
                            top.total+=1;top.add((4,k,j),{"code":"CHANGED_CELL","row":disp,"field":f,"expected":text(v),"actual":text(w)})
                del a,b,rows
        report={"schema":"reportrift.compare.v1","status":"FAIL" if top.total else "PASS","source_sha256":ah,"candidate_sha256":bh,
                "source_rows":na,"candidate_rows":nb,"matched_rows":na-mc,"missing_rows":mc,"added_rows":ac,"changed_rows":changed,"findings":top.list(),
                "totals":[{"field":"amount","source":str(sa),"candidate":str(sb),"equal":sa==sb}],"tolerance":"1.00",
                "scope":"Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification.","key_columns":KEYS}
        if top.total>5000:report.update(findings_total=top.total,findings_truncated=True)
        if con:con.close()
        return dict(report=report,partition_seconds=partition_seconds,verification_seconds=time.monotonic()-t,spill_bytes=ab+bb,hash_scope="framed Arrow IPC schema and original record batches; not original-container hashes")
