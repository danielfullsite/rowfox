import tempfile,json,unittest
from pathlib import Path
from decimal import Decimal
import pyarrow as pa,pyarrow.parquet as pq
import polars as pl,duckdb
from rowfox import core
from verification import compare_nested, compare_columnar,read_trusted_columnar,table_from_arrow
class Formats(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
    def write(self,n,s):
        p=self.root/n;p.write_text(s,encoding="utf8");return p
    def assertInvalid(self,f,*a):
        with self.assertRaises(core.InvalidInput):f(*a)
    def test_nested_exact(self):
        a=self.write("a.json",'{"x":[1,true,null,{"a.b":"é"}],"n":123456789012345678901234567890.12345}')
        b=self.write("b.json",'{"n":123456789012345678901234567890.123450,"x":[1.0,true,null,{"a.b":"é"}]}')
        self.assertEqual(compare_nested(a,b)["status"],"PASS")
        b.write_text('{"n":123456789012345678901234567890.12346,"x":[1,1,null,{"a.b":"e"}]}')
        r=compare_nested(a,b);self.assertEqual(r["findings_total"],3);self.assertEqual([e["path"] for e in r["findings"]],[["n"],["x",1],["x",3,"a.b"]])
    def test_nested_invalid(self):
        a=self.write("a.json",'{"a":[]}')
        for invalid in ('{"a":{"x":1,"x":2}}','{"a":NaN}','{"a":', '['*66+'0'+']'*66):
            b=self.write("b.json",invalid);self.assertInvalid(compare_nested,a,b)
    def test_nested_truncation_and_order(self):
        a=self.write("a.json",json.dumps(list(range(6001))))
        b=self.write("b.json",json.dumps([-1]*6001))
        r=compare_nested(a,b);self.assertEqual(r["findings_total"],6001);self.assertEqual(len(r["findings"]),5000);self.assertTrue(r["findings_truncated"])
        b.write_text(json.dumps(list(reversed(range(6001)))));self.assertEqual(compare_nested(a,b)["status"],"FAIL")
    def make_tables(self):
        schema=pa.schema([("id",pa.string()),("amount",pa.decimal128(20,4)),("active",pa.bool_()),("n",pa.int64())])
        a=pa.Table.from_pylist([dict(id="a",amount=Decimal("12.3456"),active=True,n=1),dict(id="b",amount=Decimal("20.0000"),active=False,n=2)],schema=schema)
        b=pa.Table.from_pylist([dict(id="b",amount=Decimal("20.0001"),active=False,n=2),dict(id="a",amount=Decimal("12.3456"),active=False,n=1)],schema=schema)
        return a,b
    def test_arrow_parquet_and_reference(self):
        a,b=self.make_tables();p=self.root/"a.parquet";q=self.root/"b.arrow"
        pq.write_table(a,p)
        with pa.ipc.new_file(q,b.schema) as w:w.write_table(b)
        r=compare_columnar(p,q,"id",["amount"],"0.0001")
        ar,br=read_trusted_columnar(p),read_trusted_columnar(q)
        expected=core.compare(ar,br,"id",["amount"],"0.0001")
        self.assertEqual(r,expected);self.assertEqual(r["findings"],[dict(code="CHANGED_CELL",row="a",field="active",expected="true",actual="false")])
        csv_a=self.write("a.csv","id,amount,active,n\na,12.3456,true,1\nb,20.0000,false,2\n")
        self.assertEqual(compare_columnar(csv_a,p,"id")["status"],"PASS")
    def test_polars_duckdb(self):
        a,b=self.make_tables()
        p=pl.from_arrow(a).to_arrow()
        con=duckdb.connect();con.register("b",b);q=con.execute('SELECT * FROM b ORDER BY id').fetch_arrow_table();con.close()
        x,y=(table_from_arrow(t,"0"*64) for t in (p,q))
        self.assertEqual(core.compare(x,y,"id",["amount"],"0.0001")["changed_rows"],1)
        self.assertEqual(x.rows,table_from_arrow(a,"0"*64).rows)
    def test_reject_unsupported_and_duplicates(self):
        for t in (pa.table({"id":["a"],"v":[1.1]}),pa.table({"id":["a"],"v":[[1,2]]}),pa.table({"id":["a"],"v":[b"bytes"]})):
            self.assertInvalid(table_from_arrow,t,"0"*64)
        a=pa.table({"id":["a","a"],"v":["x","x"]});b=pa.table({"id":["a"],"v":["x"]})
        self.assertInvalid(core.compare,table_from_arrow(a,"0"*64),table_from_arrow(b,"0"*64),"id",[])
if __name__=="__main__":unittest.main(verbosity=2)
