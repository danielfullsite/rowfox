"""Local self-service integration example, NOT external developer adoption.

Polars, DuckDB and pandas process data; Rowfox checks the resulting Arrow batches.
The developer explicitly approves the expected schema; lossless Arrow casts at
this boundary are distinct from the verifier, which rejects mismatched types.
"""
from pathlib import Path
from decimal import Decimal
import json,tempfile
import pyarrow as pa
import polars as pl
import duckdb
import pandas as pd
from direct_arrow_v2 import verify
schema=pa.schema([("region",pa.string()),("id",pa.int64()),("amount",pa.decimal128(24,2)),("approved",pa.bool_())])
src=pa.Table.from_pylist([{"region":"north","id":1,"amount":Decimal("20.00"),"approved":True},{"region":"south","id":1,"amount":Decimal("12.50"),"approved":None},{"region":"north","id":2,"amount":Decimal("8.75"),"approved":False}],schema=schema)
def approved_reader(value):
    if set(value.column_names)!=set(schema.names) or len(value.column_names)!=len(schema.names):
        raise ValueError("Example requires the approved schema columns")
    # Explicit per-integration contract. Arrow safe=True rejects overflow and
    # truncating decimal casts. Do not apply this to unreviewed input types.
    return value.select(schema.names).cast(schema,safe=True).to_reader(max_chunksize=65536)
def decide(result):
    with tempfile.TemporaryDirectory() as d:
        return verify(src.to_reader(),approved_reader(result),["region","id"],["amount"],"0.00",scratch=Path(d),buckets=4)["report"]
def run():
    results=[]
    polars=pl.from_arrow(src)
    p_good=polars.sort("region",descending=True).to_arrow()
    p_bad=polars.with_columns(pl.when((pl.col("region")=="north")&(pl.col("id")==1)).then(pl.col("amount")+Decimal("0.01")).otherwise(pl.col("amount")).alias("amount")).to_arrow()
    with duckdb.connect(":memory:") as con:
        con.register("upstream",src)
        d_good=con.execute("SELECT * FROM upstream ORDER BY id DESC").fetch_arrow_table()
        d_bad=con.execute("SELECT region,id,CAST(CASE WHEN region='north' AND id=1 THEN amount+0.01 ELSE amount END AS DECIMAL(24,2)) AS amount,approved FROM upstream").fetch_arrow_table()
    frame=src.to_pandas(types_mapper=pd.ArrowDtype)
    f_good=frame.sort_values("id",ascending=False)
    f_bad=frame.copy()
    f_bad.loc[(f_bad["region"]=="north")&(f_bad["id"]==1),"amount"]=Decimal("20.01")
    for name,a,b in [("polars",p_good,p_bad),("duckdb",d_good,d_bad),("pandas",pa.Table.from_pandas(f_good,preserve_index=False),pa.Table.from_pandas(f_bad,preserve_index=False))]:
        good,bad=decide(a),decide(b)
        assert good["status"]=="PASS" and good["findings"]==[]
        assert bad["status"]=="FAIL" and bad["changed_rows"]==1 and bad["findings"]==[{"code":"CHANGED_CELL","row":["north","1"],"field":"amount","expected":"20.00","actual":"20.01"}],bad
        results.append({"engine":name,"equivalent_result":good["status"],"edited_result":bad["status"],"finding":bad["findings"][0],"decision":"allow equivalent, block changed"})
    return results
if __name__=="__main__":print(json.dumps({"scope":"internal integration test; not an external user","results":run()},indent=2))
