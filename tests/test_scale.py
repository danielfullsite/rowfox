import csv
import importlib.util
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from rowfox.core import InvalidInput,compare_files
from rowfox.scale import compare_scaled

@unittest.skipUnless(sys.platform=="linux" and importlib.util.find_spec("rowfox._scale"),"optional Linux scale worker absent")
class ScaleTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.a=self.root/"a.csv";self.b=self.root/"b.csv"
    def write(self,path,header,rows,*,bom=False,line="\r\n"):
        with path.open("w",encoding="utf-8-sig" if bom else "utf-8",newline="") as f:
            writer=csv.writer(f,lineterminator=line);writer.writerow(header);writer.writerows(rows)
    def assert_clean(self):
        self.assertFalse(list(self.root.glob("rowfox-scale-*")))
    def test_reference_report_exact(self):
        rng=random.Random(711)
        header=["site","id","notes","value","other"]
        for keys in (["id"],["site","id"]):
            for variant in ("same","mixed","dense","no-overlap"):
                with self.subTest(keys=keys,variant=variant):
                    rows=[[str(i%4),str(i),["x\r\ny","é","a,b",'"q"',""][i%5],str(i%7),str(i%9)] for i in range(3100)]
                    right=[r[:] for r in rows]
                    if variant=="mixed":
                        right=right[7:]+[["new","new","n","x","x"]]
                        for r in right[::5]:r[-1]="changed"
                    if variant=="dense":
                        for r in right:r[-1]="z";r[-2]="y"
                    if variant=="no-overlap":right=[["new","new","n","x","x"]]
                    rng.shuffle(right)
                    self.write(self.a,header,rows,bom=True)
                    self.write(self.b,header,right)
                    self.assertEqual(compare_scaled(self.a,self.b,keys,scratch=self.root),compare_files(self.a,self.b,keys,[]))
                    self.assert_clean()
    def test_bom_quoted_header_and_no_newline(self):
        self.a.write_bytes(b'\xef\xbb\xbf"id","v"\n1,"a,b"\n2,z')
        self.b.write_bytes(b'id,v\n2,z\n1,"a,b"\n')
        self.assertEqual(compare_scaled(self.a,self.b,"id",scratch=self.root),compare_files(self.a,self.b,"id",[]))
        self.assert_clean()
    def test_fail_closed(self):
        self.a.write_text("id,v\n1,x\n")
        invalid=[b"id,v\n1,x\n1,z\n",b"id,v\n ,x\n",b"id,v\n1\n",b"id,v\n1,\"x\n",b"id,v\n1,\xff\n"]
        for data in invalid:
            with self.subTest(data=data):
                self.b.write_bytes(data)
                with self.assertRaises(InvalidInput):compare_scaled(self.a,self.b,"id",scratch=self.root)
                self.assert_clean()
        self.b.write_bytes(b"id,v\n1,2\n")
        for kwargs in ({"numeric":["not-present"]},{"numeric":["id"]},{"tolerance":"-1"},{"redact":True},{"source_sheet":"x"}):
            with self.assertRaises(InvalidInput):compare_scaled(self.a,self.b,"id",scratch=self.root,**kwargs)
        link=self.root/"link.csv";link.symlink_to(self.a)
        fifo=self.root/"fifo.csv";os.mkfifo(fifo)
        for path in (link,fifo):
            with self.assertRaises(InvalidInput):compare_scaled(path,self.b,"id",scratch=self.root)
        self.assert_clean()
    def test_cli_report(self):
        self.a.write_text("id,v\n1,x\n");self.b.write_text("id,v\n1,z\n")
        p=subprocess.run([sys.executable,"-m","rowfox","compare",str(self.a),str(self.b),"--key","id","--scale-scratch",str(self.root),"--json"],stdout=subprocess.PIPE,text=True)
        import json
        self.assertEqual(p.returncode,1)
        self.assertEqual(json.loads(p.stdout),compare_files(self.a,self.b,["id"],[]))
        self.assert_clean()
