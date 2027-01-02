import random,tempfile,unittest
from decimal import Decimal
from pathlib import Path
import pyarrow as pa
from direct_arrow_v2 import verify,InvalidInput,text
from rowfox import core
def reader(t,n=127):return pa.RecordBatchReader.from_batches(t.schema,t.to_batches(max_chunksize=n))
def reference(t,hash):
    return core.Table(t.column_names,[{k:text(v) for k,v in x.items()} for x in t.to_pylist()],hash,"arrow")
class ArrowGeneralTests(unittest.TestCase):
    def check(self,a,b,key,numeric=(),tol="0",buckets=4,batch=127):
        with tempfile.TemporaryDirectory() as d:
            r=verify(reader(a,batch),reader(b,batch),key,numeric,tol,scratch=d,buckets=buckets)["report"]
            self.assertEqual(list(Path(d).iterdir()),[])
        expect=core.compare(reference(a,r["source_sha256"]),reference(b,r["candidate_sha256"]),key,list(numeric),str(tol))
        self.assertEqual(r,expect)
    def test_random_composite_strings_decimals_nulls(self):
        rng=random.Random(9442)
        for n in (1,20,350,2500):
            for seed in range(3):
                typ=pa.decimal128(24,4)
                schema=pa.schema([("region",pa.string()),("id",pa.int64()),("n",typ),("label",pa.string()),("bool",pa.bool_()),("optional",typ)])
                rows=[dict(region=["é","a:","a\0","中文"," " + str(i%2)][i%5],id=i-n,n=Decimal(i-100).scaleb(-4),label=None if i%7==0 else "a,\n"+str(i),bool=None if i%11==0 else i%2==0,optional=None if i%3==0 else Decimal(i).scaleb(-4)) for i in range(n)]
                a=pa.Table.from_pylist(rows,schema=schema)
                self.check(a,a,["region","id"],["n"],"0")
                rs=[{**r,"n":r["n"]+Decimal("0.0003"),"label":None if r["label"] else "", "bool":not r["bool"],"optional":None if r["optional"] is not None else Decimal("0.0001")} for r in rows if r["id"]%7]
                rs.append(dict(region="new",id=100000+n,n=Decimal("1.0000"),label="",bool=False,optional=None))
                rng.shuffle(rs);b=pa.Table.from_pylist(rs,schema=schema).select(["optional","id","label","bool","region","n"])
                for tol in ("0","0.0002","0.0003","0.00039","999999999999999999999999"):
                    self.check(a,b,["region","id"],["n"],tol)
    def test_key_encoding(self):
        a=pa.table({"x":["a","ab","a:","a\0","中","-"],"y":["bc","c","b","c","文","1"],"v":[1,2,3,4,5,6]})
        b=a.take(pa.array([4,3,2,1,0,5]))
        self.check(a,b,["x","y"])
        self.check(a,b,"x")
        self.check(a,b,["x","y"],["v"],"0.0")
    def test_decimal_extremes_and_exact_sum(self):
        typ=pa.decimal128(24,12)
        a=pa.table({"id":[-2**63,2**63-1],"n":pa.array([Decimal("-999999999999.999999999999"),Decimal("999999999999.999999999999")],type=typ)})
        b=pa.table({"id":[2**63-1,-2**63],"n":pa.array([Decimal("-999999999999.999999999999"),Decimal("999999999999.999999999999")],type=typ)})
        for t in ("0","0.0000000000001","1999999999999.999999999997","1999999999999.999999999998","99999999999999999999999"):
            self.check(a,b,"id",["n"],t)
        # Sum beyond default Decimal precision across partitions.
        n=10000;big=pa.decimal128(24,0)
        a=pa.table({"id":range(n),"v":pa.array([Decimal("999999999999999999999999")]*n,type=big)})
        self.check(a,a,"id",["v"])
    def test_rejections(self):
        a=pa.table({"id":["x","y"],"n":[1,2]})
        cases=[pa.table({"id":["x","x"],"n":[1,2]}),pa.table({"id":["x",None],"n":[1,2]}),
               pa.table({"id":["x","\x1c"],"n":[1,2]}),pa.table({"id":["x","y"],"n":[1,None]}),
               pa.table({"id":["x","y"],"n":[1.,2.]}),pa.table({"id":["x","y"],"n":[[1],[2]]}),
               pa.table({"id":[1,2],"n":[1,2]})]
        for b in cases:
            with tempfile.TemporaryDirectory() as d:
                with self.assertRaises(InvalidInput):verify(reader(a),reader(b),"id",["n"],scratch=d,buckets=4)
                self.assertEqual(list(Path(d).iterdir()),[])
if __name__=="__main__":unittest.main(verbosity=2)
