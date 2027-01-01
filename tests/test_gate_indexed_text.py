"""Indexed simple quoted CSV / UTF-8 parity across one and composite keys."""
import csv, random, tempfile, unittest
from pathlib import Path
from rowfox.core import InvalidInput
from rowfox.gate import gate,_scan

@unittest.skipUnless(_scan is not None and hasattr(_scan,"run_multi"),"indexed text scanner unavailable")
class IndexedText(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.a=Path(self.tmp.name)/"a.csv";self.b=Path(self.tmp.name)/"b.csv"
    def write(self,p,header,rows,quoted=False):
        with p.open("w",newline="",encoding="utf8") as f:csv.writer(f,quoting=csv.QUOTE_ALL if quoted else csv.QUOTE_MINIMAL).writerows([header,*rows])
    def outcome(self,engine,keys):
        try:r=gate(self.a,self.b,keys,["amount"],engine=engine);r.pop("engine");return r
        except InvalidInput:return {"status":"INVALID"}
    def check(self,keys,expected):
        self.assertEqual(self.outcome("native",keys),self.outcome("python",keys))
        self.assertEqual(self.outcome("native",keys)["status"],expected)
    def test_disordered_unicode_single(self):
        rows=[("002","5","café, שלום 🙂"),("001","10","日本語"),("003","0","é")]
        self.write(self.a,("id","amount","label"),rows,True)
        self.write(self.b,("label","amount","id"),[(r[2],r[1],r[0]) for r in rows[::-1]])
        self.check(["id"],"PASS")
        self.assertEqual(gate(self.a,self.b,"id",["amount"])["engine"],"native")
        self.write(self.b,("id","amount","label"),[rows[2],rows[1],("002","6",rows[0][2])])
        self.check(["id"],"FAIL")
    def test_disordered_quoted_composite(self):
        rows=[("B","a,b","1.0","é"),("A","a,b","2","🙂"),("B","ab","3","中文")]
        self.write(self.a,("site","id","amount","label"),rows)
        self.write(self.b,("site","id","amount","label"),rows[::-1],True)
        self.check(["site","id"],"PASS")
        self.write(self.b,("site","id","amount","label"),[rows[2],rows[1],("B","a,b","1","different")],True)
        self.check(["site","id"],"FAIL")
        self.write(self.b,("site","id","amount","label"),[rows[1],rows[0],rows[0]],True)
        self.check(["site","id"],"INVALID")
    def test_unsafe_encoding_and_fallback(self):
        for v in (b'\xff',b'\xc0\xaf',b'\xed\xa0\x80',b'\xf4\x90\x80\x80',b'\xe2\x82',b'\x80',b'\xe0\x80\x80'):
            data=b'id,amount,label\n2,1,"'+v+b'"\n1,1,ok\n'
            self.a.write_bytes(data);self.b.write_bytes(data)
            self.assertEqual(self.outcome("auto",["id"]),{"status":"INVALID"})
            self.assertEqual(self.outcome("python",["id"]),{"status":"INVALID"})
        for text in ('escaped "quote"', "embedded\nnewline", "é"*70000):
            rows=[("002","1",text),("001","1","other")]
            self.write(self.a,("id","amount","label"),rows);self.write(self.b,("id","amount","label"),rows[::-1])
            r=gate(self.a,self.b,"id",["amount"])
            self.assertEqual(r["status"],"PASS");self.assertEqual(r["engine"],"python")
    def test_500_seeded_parity(self):
        r=random.Random(1213)
        for case in range(500):
            keys=["site","id"] if case%2 else ["id"]
            h=keys+["amount","label"];rows=[]
            for i in range(r.randrange(2,30)):
                k=[r.choice(["AA","AA,BB","001","1"]),str(i)] if len(keys)==2 else [str(i)]
                rows.append(k+[r.choice(["0","-0.0","1.00","9007199254740993"]),r.choice(["café, hello","🙂","日本語","é","","NA","x|y"])])
            o=[x.copy() for x in rows];r.shuffle(rows);r.shuffle(o);mode=r.randrange(8)
            if mode==1:o[0][-2]="5"
            elif mode==2:o[0][-1]="différence, oui"
            elif mode==3:o.pop()
            elif mode==4:o.append([*o[0][:-3],"extra","1","ok"])
            elif mode==5:o.append(o[0].copy())
            elif mode==6:o[0][-2]="not decimal"
            elif mode==7:o[0][0]=" "
            self.write(self.a,h,rows,bool(case%3));self.write(self.b,h,o,bool(case%5))
            self.assertEqual(self.outcome("native",keys),self.outcome("python",keys),(case,keys,mode))
if __name__=="__main__":unittest.main()
