"""Diagnostic only, not ranking: measure native delta, complete public report,
read/hash, and internal materialization-omitted profile build."""
import sys,importlib,importlib.util,tempfile,time,statistics,json,hashlib,random
from pathlib import Path
from lab import rowfox_benchmark as v
def load(folder,name):
    root=Path(folder,'rowfox').resolve();spec=importlib.util.spec_from_file_location(name,root/'__init__.py',submodule_search_locations=[str(root)])
    pkg=importlib.util.module_from_spec(spec);sys.modules[name]=pkg;spec.loader.exec_module(pkg)
    return importlib.import_module(name+'.core'),importlib.import_module(name+'._scan'),importlib.import_module(name+'._escapescan')
c,s,e=load('combined-universal-compact-candidate','rowfox_profile')
_,ns,ne=load('combined-dense-profile-candidate','rowfox_nofindings')
def med(f,it=40):
    x=[]
    for _ in range(it):
        a=time.perf_counter_ns();r=f();x.append((time.perf_counter_ns()-a)/1e6)
    return statistics.median(x)
out=[]
with tempfile.TemporaryDirectory() as tmp:
 for name,key,digest in v.DATASETS[:2]:
    rows=v.load(Path('rowfox-work/fixtures'),name,key,digest)
    a,b=(Path(tmp)/x for x in ('a.json','b.json'));v.write(a,rows);raw=a.read_bytes()
    for order in ('ordered','shuffled'):
     for scenario in ('same','edit-100','dense-same-length'):
      right=v.mutate(rows,key,scenario,order);v.write(b,right);rawb=b.read_bytes();k=key.encode()
      escaped=b'\\' in raw or b'\\' in rawb
      f=e.json_canonical_escape_changes if escaped else s.json_report_changes
      nf=ne.json_canonical_escape_changes if escaped else ns.json_report_changes
      d=f(raw,rawb,k);nd=nf(raw,rawb,k)
      assert d and nd and d[:5]==nd[:5] and d[6:]==nd[6:]
      result=c.compare_files(a,b,key,[]);expected=v.report(rows,right,key,list(rows[0]),v.sha(raw),v.sha(rawb));assert result==expected
      r={'case':'/'.join((name,order,scenario)),'escaped':escaped,'rows':len(rows),'findings':len(result['findings']),'native_full_ms':med(lambda:f(raw,rawb,k)), 'native_without_materialize_ms':med(lambda:nf(raw,rawb,k)), 'complete_ms':med(lambda:c.compare_files(a,b,key,[])), 'hash_read_ms':med(lambda:(hashlib.sha256(a.read_bytes()).hexdigest(),hashlib.sha256(b.read_bytes()).hexdigest()))}
      out.append(r);print(r,flush=True)
Path('world-benchmark-work/dense-profile.json').write_text(json.dumps(out,indent=2)+'\n')
