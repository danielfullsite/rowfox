from pathlib import Path
import sys, csv, io, tempfile, random, time, statistics, hashlib, importlib.util
from lab import rowfox_benchmark as v
rows=list(csv.DictReader(io.StringIO(Path('../rowfox-work/fixtures/finance-vix0.csv').read_text(),newline='')))
def mod(folder,tag):
 p=next(Path('..',folder,'rowfox').glob('_csvscan*.so')).resolve();s=importlib.util.spec_from_file_location(tag+'._csvscan',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
m1=mod('combined-plaincsv-candidate','a');m2=mod('combined-lazyrows-candidate','b')
with tempfile.TemporaryDirectory() as d:
 a=Path(d)/'a.csv';b=Path(d)/'b.csv';v.write(a,rows);v.write(b,v.mutate(rows,'DATE','mixed','shuffled'));aa=a.read_bytes();bb=b.read_bytes()
 fns={'base':lambda:m1.csv_report_changes(aa,bb,b'DATE',False,131072),'lazy':lambda:m2.csv_report_changes(aa,bb,b'DATE',False,131072),'hash':lambda:(hashlib.sha256(aa).hexdigest(),hashlib.sha256(bb).hexdigest())}
 p={k:[] for k in fns}
 for i in range(31):
  order=list(fns);random.Random(i).shuffle(order)
  for k in order:
   st=time.perf_counter_ns()
   for n in range(10):out=fns[k]()
   if i:p[k].append((time.perf_counter_ns()-st)/1e7)
 print({k:statistics.median(a) for k,a in p.items()});print(fns['base']()==fns['lazy']())
