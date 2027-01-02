import csv
import importlib.util
from decimal import localcontext, ROUND_UP
from pathlib import Path
import random
import sys
import tempfile
import unittest
from rowfox.core import InvalidInput, compare_files
from rowfox.scale import compare_scaled

@unittest.skipUnless(sys.platform=="linux" and importlib.util.find_spec("rowfox._scale"),"optional Linux scale worker absent")
class NumericScaleTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.a=self.root/"a.csv";self.b=self.root/"b.csv"
    def write(self,p,header,rows):
        with p.open("w",encoding="utf8",newline="") as f:
            w=csv.writer(f);w.writerow(header);w.writerows(rows)
    def parity(self,keys,numeric,tol="0"):
        self.assertEqual(compare_scaled(self.a,self.b,keys,numeric,tol,scratch=self.root),
                         compare_files(self.a,self.b,keys,numeric,tol))
        self.assertFalse(list(self.root.glob("rowfox-scale-*")))
    def test_schema_numeric_tolerance_and_totals(self):
        vals=["9"*60,"-"+"9"*60,"-0.00","+0.0","0."+"0"*29+"1","3.14159","-19.001"]
        for keys in ("id",["site","id"]):
            for tol in ("0","0.001","0.000000000000000000000000000001"):
                with self.subTest(keys=keys,tol=tol):
                    a=[["é",str(i),v,"old",str(i%3),"old2"] for i,v in enumerate(vals)]
                    b=[["new",r[1],r[0],r[2],r[4],"new2"] for r in a[1:]]
                    b[1][3]="0.000"
                    b[3][3]="3.14259"
                    b.append(["new","new","A","-0.000","9","new2"])
                    self.write(self.a,["site","id","amount","obsolete","count","obsolete2"],a)
                    self.write(self.b,["added","id","site","amount","count","added2"],b[::-1])
                    self.parity(keys,["count","amount"],tol)
    def test_reordered_dense_and_cap(self):
        n=12000
        a=[[str(i),"A" if i%2==0 else "é",str(i%11)+".000","text"] for i in range(n)]
        b=[["changed",str(i%11+1),str(i),r[1]] for i,r in enumerate(a)]
        random.Random(1401).shuffle(b)
        self.write(self.a,["id","site","amount","notes"],a)
        self.write(self.b,["notes","amount","id","site"],b)
        self.parity(["site","id"],["amount"])
    def test_same_value_and_tolerance_boundary(self):
        self.write(self.a,["id","amount"],[["1","+1.000"],["2","-0.00"],["3","2.001"]])
        self.write(self.b,["amount","id"],[["1","1"],["0","2"],["2.003","3"]])
        for t in ("0","0.002","0.0019"):
            self.parity("id",["amount"],t)
    def test_wide_random_decimals(self):
        rng=random.Random(571)
        def value():
            whole="".join(str(rng.randrange(10)) for _ in range(rng.randrange(1,61)))
            frac="".join(str(rng.randrange(10)) for _ in range(rng.randrange(0,31)))
            return rng.choice(["-","+",""])+whole+("."+frac if frac else "")
        left=[[str(i%7),str(i),value(),value(),"abc"] for i in range(6000)]
        right=[[r[2],r[1],r[0],r[3],r[4]] for r in left[3:]]
        for r in right[::3]:r[0]=value()
        for i in range(5):right.append([value(),"new"+str(i),"g",value(),"x"])
        rng.shuffle(right)
        self.write(self.a,["site","id","amount","tax","text"],left)
        self.write(self.b,["amount","id","site","tax","text"],right)
        for tol in ("0","0.01","9"*60):
            self.parity(["site","id"],["tax","amount"],tol)
    def test_invalid(self):
        self.write(self.a,["id","amount"],[["1","1"]])
        for bad in ("1e2","1,000",".1","1.","NaN","","9"*61,"0."+"1"*31):
            with self.subTest(bad=bad):
                self.write(self.b,["id","amount"],[["2",bad]])
                with self.assertRaises(InvalidInput):compare_scaled(self.a,self.b,"id",["amount"],scratch=self.root)
                self.assertFalse(list(self.root.glob("rowfox-scale-*")))
        self.write(self.b,["id","amount"],[["1","2"]])
        for numeric in (["id"],["missing"],["amount","amount"]):
            with self.assertRaises(InvalidInput):compare_scaled(self.a,self.b,"id",numeric,scratch=self.root)
        with localcontext() as ctx:
            ctx.rounding=ROUND_UP
            with self.assertRaises(InvalidInput):compare_scaled(self.a,self.b,"id",["amount"],scratch=self.root)
        self.write(self.b,["id","other"],[["1","x"]])
        with self.assertRaises(InvalidInput):compare_scaled(self.a,self.b,"id",["amount"],scratch=self.root)
