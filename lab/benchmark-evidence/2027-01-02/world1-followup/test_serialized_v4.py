import json,random,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from rowfox import core,_scan,_escapescan
from serialized_v4 import serialize_compare
class SerializedTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.a=Path(self.t.name)/"a.json";self.b=Path(self.t.name)/"b.json"
    def check(self,x,y,**kw):
        self.a.write_bytes(x);self.b.write_bytes(y)
        try:expected=core.compare_files(self.a,self.b,"id",[],**kw)
        except core.InvalidInput as e:
            with self.assertRaises(core.InvalidInput) as actual:serialize_compare(self.a,self.b,"id",**kw)
            self.assertEqual(str(actual.exception),str(e));return
        self.assertEqual(json.loads(serialize_compare(self.a,self.b,"id",**kw)),expected)
    def test_seeded_comparisons(self):
        r=random.Random(817)
        enc=lambda x:json.dumps(x,ensure_ascii=False,separators=(",",":")).encode()
        for escaped in (False,True):
            rows=[dict(id=f"{i:05}",x=("é\\\n\r\t\b\f\"" if escaped else "plain")+str(i),n="3",v="x"*25) for i in range(2500)]
            raw=enc(rows);self.check(raw,raw);self.check(raw,enc(list(reversed(rows))))
            dense=[{**row,"x":"changed"+row["x"],"n":"4","v":"y"} for row in rows];r.shuffle(dense)
            self.check(raw,enc(dense));self.check(raw,enc(dense[200:]+[dict(id="new",x="é",n="4",v="x")]))
            self.check(raw,enc(rows+[rows[0]]));self.check(enc(rows+[rows[0]]),raw)
            self.check(raw,enc(rows)+b"x");self.check(raw,raw.replace(b'"n":"3"',b'"n":"\\q"',1))
            self.check(raw,json.dumps(dense,ensure_ascii=True,indent=1).encode())
            self.check(raw,enc([{**row,"extra":"x"} for row in rows]))
            self.check(raw,enc([{**row,"n":4} for row in rows]))
            self.check(raw,enc(dense),redact=True)
            # Native interface itself must materialize actual JSON bytes.
            f=_escapescan.json_canonical_escape_bytes if escaped else _scan.json_report_bytes
            d=f(raw,enc(dense),b"id");self.assertIsInstance(d[5],bytes);self.assertEqual(len(json.loads(d[5])),5000)
    def test_small_and_fallback(self):
        self.check(b'[{"id":"a","v":"x"}]',b'[{"id":"a","v":"y"}]')
        self.check(b'[{"id":"a","v":"x"}]',b'[{"id":"b","v":"y"}]')
        self.check(b'[{"id":"a","v":"\\ud800"}]',b'[{"id":"a","v":"\\ud801"}]')
    def test_bound(self):
        x=b'[{"id":"a","v":"x"}]';self.a.write_bytes(x);self.b.write_bytes(x)
        with patch("serialized_v4.LIMIT",20):
            with self.assertRaises(core.InvalidInput):serialize_compare(self.a,self.b,"id")
if __name__=="__main__":unittest.main(verbosity=2)
