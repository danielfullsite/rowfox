"""Descriptive bootstrap screen; not cross-run confirmation."""
import hashlib,json,statistics,sys
from pathlib import Path
import numpy as np
rng=np.random.default_rng(20270102);results=[]
for file in sys.argv[1:]:
    path=Path(file);d=json.loads(path.read_text());cases=[]
    for c in d["cases"]:
        m=c["samples_ms"];rs=np.array(m["rowfox-serialized"]);idx=rng.integers(0,len(rs),size=(10000,len(rs)))
        for name,vals in m.items():
            if name=="rowfox-serialized":continue
            cp=np.array(vals)
            ratios=np.median(cp[idx],axis=1)/np.median(rs[idx],axis=1)
            cases.append(dict(case=c["id"],competitor=name,ratio=float(np.median(cp)/np.median(rs)),lower_95=float(np.quantile(ratios,.025)),upper_95=float(np.quantile(ratios,.975))))
    summary={}
    for name in sorted({c["competitor"] for c in cases}):
        a=[c for c in cases if c["competitor"]==name];rat=[x["ratio"] for x in a]
        summary[name]=dict(cases=len(a),wins=sum(x>1 for x in rat),median_speedup=statistics.median(rat),minimum=min(rat),at_least_3=sum(x>=3 for x in rat),at_least_5=sum(x>=5 for x in rat),lower_95_at_least_3=sum(x["lower_95"]>=3 for x in a),lower_95_at_least_5=sum(x["lower_95"]>=5 for x in a))
    results.append(dict(file=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),trials=d["trials"],summary=summary,cases=cases))
print(json.dumps(dict(scope="Descriptive paired-within-trial percentile bootstrap (10,000 resamples); 2.5th percentile lower; one run per variant, no multiple-comparison correction or independent replication. Different candidate versions must not be pooled.",runs=results),indent=2))
