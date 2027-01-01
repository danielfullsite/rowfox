"""Native composite-key differential controls; no concatenation, float, or silent PASS."""
import csv, hashlib, json, random, subprocess, sys, tempfile, unittest
from pathlib import Path
from rowfox.core import InvalidInput
from rowfox.gate import gate,_scan

@unittest.skipUnless(_scan is not None and hasattr(_scan,"run_multi"),"native composite scanner unavailable")
class NativeComposite(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.a=Path(self.tmp.name)/"a.csv";self.b=Path(self.tmp.name)/"b.csv"
    def write(self,p,header,rows,delimiter=","):
        with p.open("w",encoding="utf8",newline="") as f:csv.writer(f,delimiter=delimiter).writerows([header,*rows])
    def outcome(self,engine,keys,numeric=("amount",)):
        try:r=gate(self.a,self.b,keys,numeric,engine=engine);r.pop("engine");return r
        except InvalidInput:return {"status":"INVALID"}
    def equal(self,keys,expected=None,numeric=("amount",)):
        x=self.outcome("native",keys,numeric);y=self.outcome("python",keys,numeric)
        self.assertEqual(x,y)
        if expected is not None:self.assertEqual(x["status"],expected)
        return x
    def test_boundaries(self):
        rows=[("ab","c","1"),("a","bc","2"),("a|b","c","3"),("a","b|c","4"),("001","A","5"),("1","A","6")]
        h=("site","id","amount")
        self.write(self.a,h,rows);self.write(self.b,h,rows[::-1])
        self.equal(("site","id"),"PASS")
        self.write(self.b,h,[*rows[:-1],("1","A","5")])
        self.assertEqual(self.equal(("site","id"),"FAIL")["changed_rows"],1)
        self.write(self.b,h,[*rows,rows[0]]);self.equal(("site","id"),"INVALID")
        self.write(self.b,h,[("  ","id","1")]);self.equal(("site","id"),"INVALID")
        self.write(self.b,h,[("xx","y","1e2")]);self.equal(("site","id"),"INVALID")
    def test_schema_and_cross_delimiter(self):
        self.write(self.a,("site","id","amount","label"),[("X","1","9007199254740993","NA")])
        self.b=self.b.with_suffix(".tsv")
        self.write(self.b,("label","amount","id","site"),[("NA","9007199254740993.000","1","X")],delimiter="\t")
        self.equal(("site","id"),"PASS")
        self.write(self.b,("amount","id","site","extra"),[("9007199254740992","1","X","NA")],delimiter="\t")
        self.equal(("site","id"),"FAIL")
        self.write(self.b,("site","id","label"),[("X","1","NA")],delimiter="\t")
        self.equal(("site","id"),"INVALID")
    def test_unicode_and_complex_quoted_fallback(self):
        for rows in [[("México","1","1")],[("x","a\ny","1")],[("x",'a"y',"1")]]:
            self.write(self.a,("site","id","amount"),rows);self.write(self.b,("site","id","amount"),rows)
            r=gate(self.a,self.b,["site","id"],["amount"])
            self.assertEqual(r["status"],"PASS");self.assertEqual(r["engine"],"python")
            self.assertEqual(self.outcome("native",["site","id"]),{"status":"INVALID"})
    def test_same_digest_invalid_not_pass(self):
        self.write(self.a,("site","id","amount"),[("A","001","5"),("A","001","5")])
        self.b.write_bytes(self.a.read_bytes());self.equal(("site","id"),"INVALID")
    def test_cli_native(self):
        self.write(self.a,("site","id","amount"),[("A","001","1"),("B","001","2")])
        self.write(self.b,("site","id","amount"),[("B","001","2"),("A","001","3")])
        c=subprocess.run([sys.executable,"-m","rowfox","gate",str(self.a),str(self.b),"--key","site","--key","id","--numeric","amount","--engine","native","--json"],capture_output=True,text=True)
        self.assertEqual(c.returncode,1,c.stdout+c.stderr)
        j=json.loads(c.stdout);self.assertEqual(j["engine"],"native");self.assertEqual(j["changed_rows"],1)
        self.assertEqual(j["source_sha256"],hashlib.sha256(self.a.read_bytes()).hexdigest())
    def test_1000_seeded_parity_controls(self):
        rnd=random.Random(2171)
        nums=["1","+001.00","-0","0.000","9007199254740993","0.000000000000000000000000000001"]
        for case in range(1000):
            k=rnd.randint(2,8);keys=[f"k{i}" for i in range(k)];h=[*keys,"amount","label"]
            rows=[]
            for i in range(rnd.randint(2,30)):
                # Other components can repeat; final component guarantees unique tuples.
                rows.append([*[rnd.choice(["a","ab","b","bc","a|","001","1"]) for _ in range(k-1)],f"{i:04}",rnd.choice(nums),rnd.choice(["NA","NULL","","a|b"])])
            out=[r.copy() for r in rows];rnd.shuffle(rows);rnd.shuffle(out)
            mode=rnd.randrange(10)
            if mode==1:out[0][-2]="4"
            elif mode==2:out[0][-1]="changed"
            elif mode==3:out.pop()
            elif mode==4:out.append([*out[0][:k-1],"unique-extra","5","NA"])
            elif mode==5:out.append(out[0].copy())
            elif mode==6:out[0][-2]="1e2"
            elif mode==7:out[0][rnd.randrange(k)]=" "
            elif mode==8:out[0][-2]="0004.000";out[1][-2]="-0"
            elif mode==9:out[0][0]+="0"
            self.write(self.a,h,rows);self.write(self.b,h,out)
            self.equal(keys)
if __name__=="__main__":unittest.main()
