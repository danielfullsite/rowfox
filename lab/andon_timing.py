import json,csv,time,statistics
from pathlib import Path
from tempfile import TemporaryDirectory
from rowfox.core import read_table,compare
from andon.spec import Spec
from lab.real_world import SOURCE,KEY,NUM,generate
import andon
checks=json.loads(Path('results.json').read_text())['shared_table_spec_checks']
with SOURCE.open(newline='') as f:
 reader=csv.DictReader(f);rows=list(reader);fields=reader.fieldnames
with TemporaryDirectory(dir=Path.cwd()) as t:
 p=Path(t);src=p/'source.csv';src.write_bytes(SOURCE.read_bytes());candidate=p/'candidate.csv'
 generate(candidate,rows,fields,'equal_total_transfer')
 def fox():
  r=compare(read_table(src),read_table(candidate),KEY,NUM);assert r['status']=='FAIL'
 def a():
  r=andon.run(Spec.from_dict({'version':1,'sources':{'source':'source.csv','candidate':'candidate.csv'},'checks':checks},p))
  assert r.verdict=='FAIL'
 fox();a()
 res={'rowfox':[],'andon':[]}
 for i in range(7):
  todo=[('rowfox',fox),('andon',a)] if i%2==0 else [('andon',a),('rowfox',fox)]
  for k,fn in todo:
   begin=time.perf_counter();fn();res[k].append(round((time.perf_counter()-begin)*1000,3))
 out={'rows':len(rows),'profile':'existing NOAA equal_total_transfer injected 2 numerical cells, 17-check configured Andon spec vs native Rowfox full keyed table diff; same accept/block result, different output detail; warm Python process, same host, included file load and spec creation, one warm-up per tool, seven alternating repetitions; no cold process startup; illustrative not general superiority','result_ms':{k:{'samples':v,'median':statistics.median(v),'min':min(v),'max':max(v)} for k,v in res.items()}}
 print(json.dumps(out,indent=2));Path('timing-results.json').write_text(json.dumps(out,indent=2)+'\n')
