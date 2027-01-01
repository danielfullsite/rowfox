import unittest
from rowfox.core import compare,Table,InvalidInput
class BoundedComparison(unittest.TestCase):
    def mk(self,rows):
        return Table(['id','amount','label'],rows,'a'*64,'csv')
    def test_exact_counts_despite_truncation(self):
        a=self.mk([{'id':f'{i:06d}','amount':'1','label':'old'} for i in range(6000)])
        b=self.mk([{'id':f'{i:06d}','amount':'2','label':'new'} for i in range(6000)])
        r=compare(a,b,'id',['amount'])
        self.assertEqual(r['status'],'FAIL')
        self.assertEqual(r['changed_rows'],6000)
        self.assertEqual(r['findings_total'],12000)
        self.assertTrue(r['findings_truncated'])
        self.assertEqual(len(r['findings']),5000)
        self.assertEqual(r['totals'][0]['source'],'6000')
        self.assertEqual(r['totals'][0]['candidate'],'12000')
        rr=compare(a,b,'id',['amount'],redact=True)
        self.assertEqual(rr['findings_total'],12000)
        self.assertEqual(rr['findings'][0]['row'],'row-1')
    def test_removed_and_added_are_validated_and_counted(self):
        a=self.mk([{'id':'A','amount':'1.00','label':'x'},{'id':'B','amount':'3','label':'x'}])
        b=self.mk([{'id':'A','amount':'1','label':'x'},{'id':'C','amount':'6','label':'x'}])
        r=compare(a,b,'id',['amount'])
        self.assertEqual((r['missing_rows'],r['added_rows'],r['changed_rows']),(1,1,0))
        self.assertEqual(r['totals'][0]['source'],'4.00')
        self.assertEqual(r['totals'][0]['candidate'],'7')
        b.rows[1]['amount']='NaN'
        with self.assertRaises(InvalidInput):compare(a,b,'id',['amount'])
    def test_one_time_exact_unique_values_and_tolerance(self):
        a=self.mk([{'id':'1','amount':'9007199254740993.000000000000000000000000000001','label':'x'}])
        b=self.mk([{'id':'1','amount':'9007199254740993.000000000000000000000000000002','label':'x'}])
        self.assertEqual(compare(a,b,'id',['amount'])['status'],'FAIL')
        self.assertEqual(compare(a,b,'id',['amount'],'0.000000000000000000000000000001')['status'],'PASS')
