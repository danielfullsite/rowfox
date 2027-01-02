import csv,io,random,tempfile,time,statistics,sys,importlib.util,json
from pathlib import Path
from unittest.mock import patch
import rowfox
from rowfox import core
from lab import rowfox_benchmark as v
old= rowfox._scan
p=next(Path('../combined-jsonrank-candidate/rowfox').glob('_scan*.so')).resolve()
spec=importlib.util.spec_from_file_location('trial._scan',p);new=importlib.util.module_from_spec(spec);spec.loader.exec_module(new)
def call(a,b,key,mod):
 with patch.object(rowfox,'_scan',mod),patch.object(core,'_text_table',mod.text_table):
  return v.rowfox(a,b,key)
out=[]
with tempfile.TemporaryDirectory() as d:
 for name,key,digest in v.DATASETS[1:]:
  raw=(Path('../rowfox-work/fixtures')/(name+'0.csv')).read_bytes();assert v.sha(raw)==digest
  rows=list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True))
  if name=='airport-codes':rows=random.Random(1401).sample(rows,20000)
  rows.sort(key=lambda x:x[key])
  a,b=[Path(d)/(x+'.json') for x in ('a','b')];v.write(a,rows)
  for order in ['ordered','shuffled']:
   for scenario in ['same','edit-100','mixed']:
    right=v.mutate(rows,key,scenario,order);v.write(b,right)
    expected=v.report(rows,right,key,list(rows[0]),v.sha(a.read_bytes()),v.sha(b.read_bytes()))
    samples={'a':[],'b':[],'new':[]};mods={'a':old,'b':old,'new':new};rng=random.Random(1401)
    for i in range(-1,9):
     k=list(samples);rng.shuffle(k)
     for x in k:
      t=time.perf_counter_ns();got=call(a,b,key,mods[x]);elapsed=(time.perf_counter_ns()-t)/1e6
      assert got==expected
      if i>=0:samples[x].append(elapsed)
    r=dict(id='/'.join((name,order,scenario)),samples_ms=samples,ratio=statistics.median(samples['a'])/statistics.median(samples['new']),aa=statistics.median(samples['a'])/statistics.median(samples['b']))
    out.append(r);print(r['id'],r['ratio'],r['aa'],flush=True)
Path('jsonrank-ab.json').write_text(json.dumps(out,indent=2)+'\n')
