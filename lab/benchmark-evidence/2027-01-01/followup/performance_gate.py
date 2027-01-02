"""Strict holdout evidence gate; no timing or reference errors are ignored."""
from __future__ import annotations
import argparse
import hashlib
import itertools
import json
import math
import random
import statistics
from pathlib import Path

EXPECTED={"/".join(x) for x in itertools.product(
    ("finance-vix","airport-codes"),("csv","json"),("ordered","shuffled"),
    ("same","edit-100","mixed"))}

def sample_values(obs, trials):
    if obs.get("status")!="PASS":raise ValueError("reference report mismatch or adapter error")
    v=obs.get("samples_ms")
    if not isinstance(v,list) or len(v)!=trials or len(v)<7 or any(type(x) not in (float,int) or not math.isfinite(x) or x<=0 for x in v):
        raise ValueError("invalid timing samples")
    if not math.isclose(statistics.median(v),obs.get("median_ms",0),rel_tol=1e-9):
        raise ValueError("median mismatch")
    return v

def bootstrap_lower(a,b,seed,draws=4000):
    """Deterministic percentile bootstrap of median competitor / median Rowfox.
    This is a screening interval, not a guarantee of independent observations.
    """
    rng=random.Random(seed)
    ratios=sorted(statistics.median(rng.choices(a,k=len(a)))/statistics.median(rng.choices(b,k=len(b))) for _ in range(draws))
    return ratios[int(.025*draws)]

def evaluate(paths, min_runs=2, draws=4000):
    runs=[];seen=set();fingerprint=None;case_fingerprints=None
    for path in paths:
        p=Path(path);raw=p.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        if digest in seen:raise ValueError("duplicate run content")
        seen.add(digest);doc=json.loads(raw)
        if doc.get("polars_threads")!=1 or not isinstance(doc.get("affinity"),list) or len(doc["affinity"])!=1:
            raise ValueError("expected single CPU affinity and one Polars thread")
        if not isinstance(doc.get("trials"),int) or doc["trials"]<7:raise ValueError("insufficient trials")
        fp={k:doc.get(k) for k in ("source_fingerprints","platform","python","dependencies","affinity","trials")}
        if not fp["source_fingerprints"] or any(fp[k] is None for k in fp):raise ValueError("missing provenance")
        if fingerprint is None:fingerprint=fp
        elif fp!=fingerprint:raise ValueError("runs differ in build, environment or protocol")
        cases=doc["cases"];ids=[c["id"] for c in cases]
        if len(ids)!=len(EXPECTED) or set(ids)!=EXPECTED:raise ValueError("missing, extra or duplicate holdout case")
        hashes={c["id"]:tuple(c.get(k) for k in ("source_rows","fixture_sha256","source_sha256","candidate_sha256","report_sha256")) for c in cases}
        # The fixture and report identities must be explicit and stable across runs.
        if any(any(x is None for x in v) for v in hashes.values()):raise ValueError("missing fixture/report identity")
        if case_fingerprints is None:case_fingerprints=hashes
        elif case_fingerprints!=hashes:raise ValueError("fixture or expected report changed")
        results=[]
        for c in cases:
            required={"rowfox","polars","duckdb","pandas"} | ({"orjson"} if "/json/" in c["id"] else set())
            obs=c["observations"]
            if set(obs)!=required:raise ValueError("missing or extra comparator")
            samples={k:sample_values(v,doc["trials"]) for k,v in obs.items()}
            a,b=samples["polars"],samples["rowfox"]
            ratio=statistics.median(a)/statistics.median(b)
            low=bootstrap_lower(a,b,c["id"],draws)
            results.append({"case":c["id"],"ratio":ratio,"bootstrap_lower_95":low,"pass":ratio>=3 and low>=3})
        runs.append({"path":p.name,"sha256":digest,"cases":results,"median_3x":sum(x["ratio"]>=3 for x in results),"screened_3x":sum(x["pass"] for x in results)})
    return {"status":"PASS" if len(runs)>=min_runs and all(r["screened_3x"]==24 for r in runs) else "FAIL",
            "minimum_distinct_runs":min_runs,"observed_runs":len(runs),
            "scope":"Full equivalent reference reports, fixed 24-case holdout; percentile bootstrap is a screen for timing noise. No independent developer reproduction implied. Runs must be acquired serially on a controlled machine.",
            "runs":runs}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("runs",nargs="+");p.add_argument("--output",type=Path);args=p.parse_args()
    try:r=evaluate(args.runs)
    except (ValueError,KeyError,TypeError,OSError) as e:r={"status":"INVALID","error":str(e)}
    body=json.dumps(r,indent=2)+"\n"
    if args.output:args.output.write_text(body)
    else:print(body,end="")
    return {"PASS":0,"FAIL":1,"INVALID":2}[r["status"]]
if __name__=="__main__":raise SystemExit(main())
