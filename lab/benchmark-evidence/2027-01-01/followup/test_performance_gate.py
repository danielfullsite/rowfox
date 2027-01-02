import json,tempfile,unittest
from pathlib import Path
from performance_gate import EXPECTED,evaluate

class PerformanceGateTests(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.TemporaryDirectory();self.addCleanup(self.d.cleanup);self.root=Path(self.d.name)
    def make(self,name,ratio=4,*,missing=False,changed=False,noisy=False):
        cases=[]
        for i,id in enumerate(sorted(EXPECTED)):
            samples=[1.0]*7
            other=[ratio]*7 if not noisy else [0.5,0.7,0.9,ratio,ratio,ratio,ratio]
            obs={"rowfox":{"status":"PASS","samples_ms":samples,"median_ms":1.0}}
            for k in ({"polars","duckdb","pandas"}|({"orjson"} if "/json/" in id else set())):
                obs[k]={"status":"PASS","samples_ms":other,"median_ms":ratio}
            cases.append({"id":id,"source_rows":100,"fixture_sha256":"a","source_sha256":"b","candidate_sha256":"c","report_sha256":"d" if not changed else "e","observations":obs})
        if missing:cases.pop()
        data={"trials":7,"source_fingerprints":{"engine":"x"},"platform":"test","python":"test","dependencies":{},"affinity":[1],"polars_threads":1,"cases":cases,"run":name}
        p=self.root/name;p.write_text(json.dumps(data));return p
    def test_gate(self):
        a,b=self.make("a"),self.make("b")
        self.assertEqual(evaluate([a],draws=100)["status"],"FAIL")
        self.assertEqual(evaluate([a,b],draws=100)["status"],"PASS")
        self.assertEqual(evaluate([a,self.make("slow",2.99)],draws=100)["status"],"FAIL")
        self.assertEqual(evaluate([a,self.make("noise",4,noisy=True)],draws=100)["status"],"FAIL")
    def test_invalid(self):
        a=self.make("a")
        for b in (a,self.make("missing",missing=True),self.make("changed",changed=True)):
            with self.assertRaises(ValueError):evaluate([a,b],draws=100)
if __name__=="__main__":unittest.main()
