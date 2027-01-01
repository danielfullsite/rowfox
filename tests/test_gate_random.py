import csv,random,tempfile,unittest
from pathlib import Path
from rowfox.core import InvalidInput
from rowfox.gate import gate,_scan
@unittest.skipIf(_scan is None,'optional native extension unavailable')
class RandomGate(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.a=Path(self.tmp.name)/'a.csv';self.b=Path(self.tmp.name)/'b.csv'
    def write(self,p,rows,header=('id','amount','label')):
        with p.open('w',encoding='ascii',newline='') as f:csv.writer(f).writerows([header,*rows])
    def outcome(self,engine):
        try:
            r=gate(self.a,self.b,'id',['amount'],engine=engine);r.pop('engine');return r
        except InvalidInput:return {'status':'INVALID'}
    def test_random_exact_and_numeric_equivalence(self):
        rng=random.Random(412);a=[[f'{i:08}',str(i),'NA'] for i in range(1000)]
        b=[r.copy() for r in a];rng.shuffle(a);rng.shuffle(b);b[3][1]+='.000'
        self.write(self.a,a);self.write(self.b,b);self.assertEqual(self.outcome('native'),self.outcome('python'));self.assertEqual(self.outcome('native')['status'],'PASS')
        b[3][1]='999999';self.write(self.b,b);self.assertEqual(self.outcome('native'),self.outcome('python'));self.assertEqual(self.outcome('native')['changed_rows'],1)
    def test_duplicate_absent_or_matched_is_invalid(self):
        self.write(self.a,[['b','1','x'],['a','2','y']])
        for b in [[['c','1','x'],['c','2','y']],[['a','1','x'],['b','1','x'],['a','2','y']]]:
            self.write(self.b,b);self.assertEqual(self.outcome('native'),{'status':'INVALID'})
        self.write(self.a,[['b','1','x'],['a','2','y'],['b','2','y']]);self.write(self.b,[['c','1','x']]);self.assertEqual(self.outcome('native'),{'status':'INVALID'})
    def test_500_seeded_random_parity(self):
        rng=random.Random(1984)
        for case in range(500):
            a=[[f'{i:03}',rng.choice(['1','-0','0.000','9007199254740993','0.000000000000000000000000000001']),rng.choice(['a','b','NA','NULL',''])] for i in range(rng.randrange(2,30))]
            b=[x.copy() for x in a];rng.shuffle(a);rng.shuffle(b)
            mode=rng.randrange(8)
            if mode==1:b[0][1]='4'
            if mode==2:b[0][2]='changed'
            if mode==3:b.pop()
            if mode==4:b.append(['extra','9','x'])
            if mode==5:b.append(b[0].copy())
            if mode==6:b[0][1]='invalid'
            if mode==7:b[0][0]=' '
            self.write(self.a,a);self.write(self.b,b)
            self.assertEqual(self.outcome('native'),self.outcome('python'),(case,mode))
if __name__=='__main__':unittest.main()
