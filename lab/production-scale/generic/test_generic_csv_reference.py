import csv,random,tempfile,unittest
from pathlib import Path
from generic_csv_reference import report
from rowfox import core
class TestReference(unittest.TestCase):
    def test_composite_and_scale(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);a,b=root/'a.csv',root/'b.csv';rng=random.Random(1401)
            header=['area','id','text','number']
            rows=[['á' if i%2 else 'zone',str(i),'quoted,"\n中' if i%5==0 else '\x00x',str(i)] for i in range(20000)]
            right=[r[:] for r in rows[1:]]
            for r in right[::2]:r[2]='edited'
            right.append(['new','1','x','0']);rng.shuffle(right)
            for p,rr in ((a,rows),(b,right)):
                with p.open('w',newline='',encoding='utf8') as f:csv.writer(f).writerows([header]+rr)
            expected=core.compare(core.read_table(a),core.read_table(b),['area','id'],[])
            actual=report(a,b,['area','id'],root)
            self.assertEqual(expected,actual)
            self.assertEqual([],list(root.glob('rowfox-reference-*')))
            for opts in ({'max_rows':1},{'max_db_bytes':4096},{'max_input_bytes':1},{'max_record_chars':16},{'min_free_bytes':10**18}):
                with self.assertRaises(Exception):report(a,b,['area','id'],root,**opts)
                self.assertEqual([],list(root.glob('rowfox-reference-*')))
            with b.open('a',newline='',encoding='utf8') as f:csv.writer(f).writerow(right[0])
            with self.assertRaises(Exception):report(a,b,['area','id'],root)
            self.assertEqual([],list(root.glob('rowfox-reference-*')))
if __name__=='__main__':unittest.main()
