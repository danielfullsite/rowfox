import json,os,random,subprocess,sys
from pathlib import Path
methods=["rowfox-v2","rowfox-v3","rowfox-object","polars","duckdb","orjson","pandas"]
scenarios=["same","mixed","edit-100"]
rng=random.Random(2871)
source=Path("world-benchmark-work/next_arrow/memory_full_report.py").read_text()
out=[]
for trial in range(3):
    tasks=[(m,s) for m in methods for s in scenarios];rng.shuffle(tasks)
    for m,s in tasks:
        p=subprocess.run([sys.executable,"-","--method",m,"--scenario",s,"--dir","world-benchmark-work/universal-memory-input"],input=source,text=True,capture_output=True,check=True)
        r=json.loads(p.stdout);r["trial"]=trial;out.append(r);print(m,s,r["end_peak_kib"],flush=True)
        Path("world-benchmark-work/next-arrow-memory.json").write_text(json.dumps(out,indent=2)+"\n")
