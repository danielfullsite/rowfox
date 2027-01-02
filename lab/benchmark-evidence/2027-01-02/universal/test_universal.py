import unittest
from decimal import Decimal
import pyarrow as pa
import pandas as pd
import polars as pl
import duckdb
from rowfox import core
from universal import compare,from_pandas

class UniversalTests(unittest.TestCase):
    def invalid(self,*args,**kw):
        with self.assertRaises(core.InvalidInput):compare(*args,**kw)
    def test_same_tables_cross_ecosystem(self):
        s=pa.schema([('id',pa.string()),('amount',pa.decimal128(18,4)),('n',pa.int64()),('ok',pa.bool_())])
        p=pd.DataFrame({'id':['b','a'],'amount':[Decimal('3.1250'),Decimal('2.5000')],'n':[2,1],'ok':[True,False]})
        a=from_pandas(p,s);b=pl.from_arrow(a).sort('id')
        con=duckdb.connect();con.register('local_snapshot',a)
        c=con.execute('SELECT * FROM local_snapshot ORDER BY id').fetch_arrow_table();con.close()
        for x,y in ((a,b),(b,c),(a,c)):
            self.assertEqual(compare(x,y,'id')['status'],'PASS')
    def test_float_not_silently_decimal(self):
        a=pa.table({'id':['a'],'v':pa.array([Decimal('0.1')],type=pa.decimal128(3,1))})
        b=pa.table({'id':['a'],'v':[0.1]})
        self.assertEqual(compare(a,b,'id')['status'],'FAIL')
        self.assertEqual(compare(a,b,'id',tolerances={('v',):'0.00000000000000001'})['status'],'PASS')
        b=pa.table({'id':['a'],'v':[0.125]});a=pa.table({'id':['a'],'v':pa.array([Decimal('0.125')],type=pa.decimal128(4,3))})
        self.assertEqual(compare(a,b,'id')['status'],'PASS')
    def test_nested_reordered_and_tolerance(self):
        t=pa.struct([('amount',pa.decimal128(10,3)),('flags',pa.list_(pa.bool_()))])
        a=pa.table({'id':['a','b'],'v':pa.array([{'amount':Decimal('1.001'),'flags':[True,False]},{'amount':Decimal('2.0'),'flags':[True]}],type=t)})
        b=pa.table({'id':['b','a'],'v':pa.array([{'amount':Decimal('2.0'),'flags':[True]},{'amount':Decimal('1.002'),'flags':[False,True]}],type=t)})
        r=compare(a,b,'id',tolerances={('v','amount'):'0.001'})
        self.assertEqual(r['changed_rows'],1);self.assertEqual(r['findings_total'],2)
        self.assertEqual([x['path'] for x in r['findings']],[['v','flags',0],['v','flags',1]])
    def test_membership_and_schema(self):
        a=pa.table({'id':['a','b'],'v':['x','y']})
        b=pa.table({'id':['b','c'],'v':[1,2],'extra':[True,False]})
        r=compare(a,b,'id')
        self.assertEqual(r['status'],'FAIL');self.assertEqual(r['missing_rows'],1);self.assertEqual(r['added_rows'],1)
        self.assertEqual({x['code'] for x in r['findings']},{'LOGICAL_TYPE_CHANGED','ADDED_COLUMN','MISSING_ROW','ADDED_ROW','TYPE_CHANGED'})
    def test_duplicate_blank_and_nonfinite_unshared(self):
        a=pa.table({'id':['a'],'v':[1.0]})
        for b in (pa.table({'id':['a','a'],'v':[1.,1.]}),pa.table({'id':[' '],'v':[1.]}),pa.table({'id':['b'],'v':[float('inf')]}),pa.table({'id':['b'],'v':[float('nan')]})):
            self.invalid(a,b,'id')
    def test_invalid_tolerance_and_unsupported(self):
        a=pa.table({'id':['a'],'v':['1']})
        for tol in ({('missing',):'0.1'},{('v',):'0.1'},{('id',):'0.1'},{('v',):'-1'}):
            self.invalid(a,a,'id',tolerances=tol)
        self.invalid(a,pa.table({'id':['a'],'v':[b'1']}),'id')
    def test_pandas_nan_and_cast_rejected(self):
        for val,t in [(float('nan'),pa.float64()),(1.0,pa.int64()),(9007199254740993,pa.float64()),(0.1,pa.float32()),('1',pa.int64())]:
            with self.assertRaises(core.InvalidInput):from_pandas(pd.DataFrame({'id':['a'],'v':[val]}),pa.schema([('id',pa.string()),('v',t)]))
    def test_finding_bound(self):
        n=6001
        a=pa.table({'id':[str(i) for i in range(n)],'v':[0]*n})
        b=pa.table({'id':[str(i) for i in range(n)],'v':[1]*n})
        r=compare(a,b,'id');self.assertEqual(r['findings_total'],n);self.assertEqual(len(r['findings']),5000);self.assertTrue(r['findings_truncated'])
    def test_composite_and_null(self):
        a=pa.table({'site':['a','a'],'id':['1','2'],'v':pa.array([None,1],type=pa.int64())})
        b=pa.table({'site':['a','a'],'id':['2','1'],'v':pa.array([1,None],type=pa.int64())})
        self.assertEqual(compare(a,b,['site','id'])['status'],'PASS')
if __name__=='__main__':unittest.main(verbosity=2)
