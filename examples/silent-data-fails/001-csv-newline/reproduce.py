"""Minimal synthetic control of Python newline handling in LlamaIndex PR #25268.
Not execution of the full LlamaIndex package or its upstream test corpus."""
import csv, json, subprocess, sys, tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as d:
    root=Path(d);source=root/'source.csv'
    with source.open('w',encoding='utf-8',newline='') as f:
        writer=csv.writer(f);writer.writerow(['id','text'])
        writer.writerows([['A','first\nsecond'],['B','first\r\nsecond'],['C','first\rsecond']])
    results={}
    for label,newline in [('old',None),('candidate_fix','')]:
        with source.open(encoding='utf-8',newline=newline) as f:rows=list(csv.reader(f))
        candidate=root/(label+'.csv')
        with candidate.open('w',encoding='utf-8',newline='') as f:csv.writer(f).writerows(rows)
        p=subprocess.run([sys.executable,'-m','rowfox','compare',str(source),str(candidate),'--key','id','--json'],capture_output=True,text=True)
        result=json.loads(p.stdout)
        results[label]={'exit':p.returncode,'rows':len(rows)-1,'cells':{x[0]:x[1] for x in rows[1:]},'result':result}
    assert results['old']['exit']==1 and results['candidate_fix']['exit']==0
    assert results['old']['rows']==results['candidate_fix']['rows']==3
    assert results['old']['cells']['B']=='first\nsecond' and results['old']['cells']['C']=='first\nsecond'
    assert results['candidate_fix']['cells']['B']=='first\r\nsecond' and results['candidate_fix']['cells']['C']=='first\rsecond'
    print(json.dumps({'scope':'Synthetic 3-row reproduction of newline handling; not full LlamaIndex package. Rowfox portable source 28106e87ea28e692e994778ff7472efc1348615b','control':results},indent=2))
