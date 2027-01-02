import random,tempfile,unittest
from pathlib import Path
import pyarrow as pa
from direct_arrow import verify,InvalidInput
from rowfox import core
def reader(t,n=65):return pa.RecordBatchReader.from_batches(t.schema,t.to_batches(max_chunksize=n))
def text(v):return str(v).lower() if isinstance(v,bool) else str(v)
def reference(t,hash):
    return core.Table(t.column_names,[{k:text(v) for k,v in x.items()} for x in t.to_pylist()],hash,"arrow")
class ArrowTests(unittest.TestCase):
    def check(self,a,b,numeric=(),tol=0,buckets=4,batch=65):
        with tempfile.TemporaryDirectory() as d:
            r=verify(reader(a,batch),reader(b,batch),"id",numeric,tol,scratch=d,buckets=buckets)["report"]
            self.assertEqual(list(Path(d).iterdir()),[])
        expect=core.compare(reference(a,r["source_sha256"]),reference(b,r["candidate_sha256"]),"id",list(numeric),str(tol))
        self.assertEqual(r,expect)
    def test_controls(self):
        rng=random.Random(280)
        for n in (1,19,300,7000):
            ids=list(range(-n,n,2));rng.shuffle(ids)
            rows=[{"id":i,"n":i%7,"s":'中,"\n'+str(i),"b":i%3==0} for i in ids]
            a=pa.Table.from_pylist(rows)
            self.check(a,a,numeric=["n"])
            rs=[{**r,"n":r["n"]+2,"s":"変"+str(r["id"]),"b":not r["b"]} for r in rows if r["id"]%5]
            rs += [{"id":2*n,"n":-2,"s":"", "b":False}]
            rng.shuffle(rs);b=pa.Table.from_pylist(rs).select(["b","n","id","s"]).append_column("new",pa.array([""]*len(rs)))
            self.check(a,b,["n"],1)
            self.check(a,b,["n"],2)
    def test_extreme_int64(self):
        a=pa.table({"id":[-2**63,2**63-1],"n":[-2**63,2**63-1]})
        b=pa.table({"id":[2**63-1,-2**63],"n":[-2**63,2**63-1]})
        self.check(a,b,["n"],2**64-2)
        self.check(a,b,["n"],2**64-1)
    def test_reject(self):
        a=pa.table({"id":[1,2],"n":[1,2]})
        cases=[pa.table({"id":[1,1],"n":[1,2]}),pa.table({"id":[1,2],"n":[1,None]}),
               pa.table({"id":[1,2],"n":[1.,2.]}),pa.table({"id":[1,2],"n":["1","2"]}),
               pa.table({"id":[1,2],"extra":[1,2]})]
        for b in cases:
            with tempfile.TemporaryDirectory() as d:
                with self.assertRaises(InvalidInput):verify(reader(a),reader(b),"id",scratch=d,buckets=4)
                self.assertEqual(list(Path(d).iterdir()),[])
if __name__=="__main__":unittest.main(verbosity=2)
