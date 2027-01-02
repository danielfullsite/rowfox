"""Separate direct Polars protocol; never replaces full four-comparator gate."""
import argparse,hashlib,json,statistics
from pathlib import Path
from performance_gate import EXPECTED,bootstrap_lower,sample_values
def evaluate(paths):
    assert len(paths)==2
    provenance=None;identities=None;seen=set();runs=[]
    for p in paths:
        raw=p.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert digest not in seen;seen.add(digest);doc=json.loads(raw)
        assert doc["trials"]==15 and len(doc["affinity"])==1 and doc["polars_threads"]==1
        fp={k:doc[k] for k in ("source_fingerprints","platform","python","dependencies","affinity","trials")}
        assert provenance is None or provenance==fp;provenance=fp
        cases=doc["cases"];assert len(cases)==24 and {c["id"] for c in cases}==EXPECTED
        ids={c["id"]:tuple(c[k] for k in ("fixture_sha256","source_sha256","candidate_sha256","report_sha256","source_rows")) for c in cases}
        assert identities is None or identities==ids;identities=ids
        results=[]
        for c in cases:
            assert set(c["observations"])=={"polars","rowfox"}
            p1=sample_values(c["observations"]["polars"],15);p2=sample_values(c["observations"]["rowfox"],15)
            ratio=statistics.median(p1)/statistics.median(p2);lo=bootstrap_lower(p1,p2,c["id"],4000)
            results.append({"case":c["id"],"ratio":ratio,"bootstrap_lower_95":lo,"pass":ratio>=3 and lo>=3})
        runs.append({"path":p.name,"sha256":digest,"median_3x":sum(c["ratio"]>=3 for c in results),"screened_3x":sum(c["pass"] for c in results),"cases":results})
    return {"status":"PASS" if all(r["screened_3x"]==24 for r in runs) else "FAIL","scope":"Separate fixed 24-case Polars full-report direct comparison, 15 trials each, two serial processes. Not replacement for previous multi-comparator gate; no external reproduction.","runs":runs}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("runs",nargs=2,type=Path);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    r=evaluate(a.runs);a.output.write_text(json.dumps(r,indent=2)+"\n");print(r["status"],[(q["median_3x"],q["screened_3x"]) for q in r["runs"]])
