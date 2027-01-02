import csv,random,tempfile,unittest
from pathlib import Path
from rowfox.core import InvalidInput
from rowfox.gate import gate,_scan
class QuoteGate(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.a=Path(self.tmp.name)/'a.csv';self.b=Path(self.tmp.name)/'b.csv'
    def write(self,p,rows,quoted=False):
        with p.open('w',encoding='utf8',newline='') as fp:
            csv.writer(fp,quoting=csv.QUOTE_ALL if quoted else csv.QUOTE_MINIMAL).writerows(rows)
    def result(self,engine):
        try:
            r=gate(self.a,self.b,'id',['amount'],engine=engine);r.pop('engine');return r
        except InvalidInput:return {'status':'INVALID'}
    def test_simple_unicode_and_quoted_literal(self):
        self.a.write_text('id,amount,label\n001,1.00,"café, hello"\n002,-0,abc\n',encoding='utf-8')
        self.b.write_text('id,amount,label\n001,1,"café, hello"\n002,0.0,"abc"\n',encoding='utf-8')
        r=self.result('auto');self.assertEqual(r['status'],'PASS');self.assertEqual(r,self.result('python'))
        if _scan:self.assertEqual(gate(self.a,self.b,'id',['amount'])['engine'],'native')
    def test_fallback_complex_csv(self):
        for data in ['a"b','a\nb','a\rb','🙂\n"z"']:
            self.write(self.a,[['id','amount','label'],['001','1',data]],True);self.write(self.b,[['id','amount','label'],['001','2',data]],True)
            self.assertEqual(self.result('auto'),self.result('python'))
            self.assertEqual(self.result('auto')['status'],'FAIL')
    def test_failure_and_invalid_late(self):
        self.a.write_text('id,amount,label\n001,1,"é"\n002,2,"é"\n',encoding='utf-8')
        for bad in ['001,1,"é"\n002,1e2,"é"\n','001,1,"é"\n002,2,"unterminated','001,1,"é"\n001,2,"é"\n','001,1,"é"\n002,2,"é",extra\n']:
            self.b.write_text('id,amount,label\n'+bad,encoding='utf-8')
            self.assertEqual(self.result('auto'),{'status':'INVALID'})
            self.assertEqual(self.result('python'),{'status':'INVALID'})
        for bad_utf8 in (b'\xff',b'\xc0\xaf',b'\xed\xa0\x80',b'\xf4\x90\x80\x80',b'\xe2\x82',b'\x80',b'\xe0\x80\x80'):
            self.b.write_bytes(b'id,amount,label\n001,1,"'+bad_utf8+b'"\n')
            self.assertEqual(self.result('auto'),{'status':'INVALID'})
            self.assertEqual(self.result('python'),{'status':'INVALID'})
    def test_unicode_keys_use_portable(self):
        self.write(self.a,[['id','amount','label'],['é','1','a'],['🙂','2','b']]);self.write(self.b,[['id','amount','label'],['é','1','a'],['🙂','2','b']])
        self.assertEqual(self.result('auto'),self.result('python'))
        self.assertEqual(gate(self.a,self.b,'id',['amount'])['engine'],'python')
    def test_200_seeded_differential_cases(self):
        rng=random.Random(721)
        labels=['a','same','a,b','café','🙂','a"b','line\nfeed','a\rb','', 'NA','NULL']
        for trial in range(200):
            header=['id','amount','label']
            rows=[[f'{i:03}',rng.choice(['1','1.0','-0.00','0','+0','-10.5','9007199254740993']),rng.choice(labels)] for i in range(5)]
            out=[r.copy() for r in rows]
            mode=rng.randrange(7)
            if mode==1:out[3][1]='999'
            if mode==2:out[3][2]='different'
            if mode==3:out.reverse()
            if mode==4:out.pop()
            if mode==5:out[4][0]=out[0][0]
            if mode==6:out[4][1]='invalid'
            self.write(self.a,[header,*rows],rng.choice([True,False]));self.write(self.b,[header,*out],rng.choice([True,False]))
            self.assertEqual(self.result('auto'),self.result('python'),(trial,mode))
if __name__=='__main__':unittest.main()
