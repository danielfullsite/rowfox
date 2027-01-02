import tempfile,unittest
from pathlib import Path
import pyarrow as pa
from rowfox import core
from stream_bridge import compare_streams
def reader(t):return pa.RecordBatchReader.from_batches(t.schema,t.to_batches(max_chunksize=2))
class StreamBridgeTests(unittest.TestCase):
    def run_compare(self,a,b,**kw):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            try:return compare_streams(reader(a),reader(b),'id',scratch=p,**kw)
            finally:self.assertEqual(list(p.iterdir()),[])
    def test_simple(self):
        a=pa.table({'id':['b','a'],'n':[1,2],'x':['a,b','中\n"']})
        b=pa.table({'x':['中\n"','a,b'],'n':[2,1],'id':['a','b']})
        self.assertEqual(self.run_compare(a,b,numeric=['n'])['report']['status'],'PASS')
    def test_trusted_parquet_batches(self):
        import pyarrow.parquet as pq
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);x=root/'a.parquet';y=root/'b.parquet'
            a=pa.table({'id':['a','b'],'v':[4,5]})
            b=pa.table({'id':['b','a'],'v':[5,4]})
            pq.write_table(a,x,row_group_size=1);pq.write_table(b,y,row_group_size=1)
            left,right=(pq.ParquetFile(p) for p in (x,y))
            readers=[pa.RecordBatchReader.from_batches(f.schema_arrow,f.iter_batches(batch_size=1,use_threads=False)) for f in (left,right)]
            r=compare_streams(*readers,'id',['v'],scratch=root)
            self.assertEqual(r['report']['status'],'PASS')
            self.assertEqual(set(root.iterdir()),{x,y})
    def test_reject_null_float_kind_duplicate_and_limit(self):
        a=pa.table({'id':['a'],'v':['']})
        for b in (pa.table({'id':['a'],'v':pa.array([None],type=pa.string())}),
                  pa.table({'id':['a'],'v':[1.0]}),
                  pa.table({'id':['a'],'v':[1]}),
                  pa.table({'id':['a','a'],'v':['','']})):
            with self.assertRaises(core.InvalidInput):self.run_compare(a,b)
        with self.assertRaises(core.InvalidInput):self.run_compare(a,a,max_bytes=2)
if __name__=='__main__':unittest.main(verbosity=2)
