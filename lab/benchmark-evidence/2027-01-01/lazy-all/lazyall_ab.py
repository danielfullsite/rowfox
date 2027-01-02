"""Paired A/A/B reference-report screen of all 120 ordinary and 24 large cases."""
import csv,io,json,random,tempfile,time,statistics,importlib.util,sys,os,platform
from pathlib import Path
from unittest.mock import patch
import rowfox
from rowfox import core
from lab import rowfox_benchmark as v
def loadcore(folder,tag):
    root=Path(folder,"rowfox").resolve()
    spec=importlib.util.spec_from_file_location(tag,root/"__init__.py",submodule_search_locations=[str(root)])
    pkg=importlib.util.module_from_spec(spec);sys.modules[tag]=pkg;spec.loader.exec_module(pkg)
    core=importlib.import_module(tag+".core")
    assert Path(core.__file__).resolve()==root/"core.py"
    return core
base=loadcore("../combined-plaincsv-candidate","rowfox_base")
trial=loadcore("../combined-lazyall-candidate","rowfox_trial")
def call(a,b,key,core):
    try:return core.compare_files(a,b,key,[])
    except core.InvalidInput:return {"status":"INVALID"}
def pair(a,b,key,expected,trials=7,loops=2):
    samples={k:[] for k in ('a','b','candidate')};methods={'a':base,'b':base,'candidate':trial};rng=random.Random(1401)
    for i in range(-1,trials):
        order=list(samples);rng.shuffle(order)
        for k in order:
            t=time.perf_counter_ns()
            for _ in range(loops):got=call(a,b,key,methods[k])
            elapsed=(time.perf_counter_ns()-t)/1e6/loops
            assert got==expected,(a,b,key,k)
            if i>=0:samples[k].append(elapsed)
    return dict(samples_ms=samples,ratio=statistics.median(samples['a'])/statistics.median(samples['candidate']),aa=statistics.median(samples['a'])/statistics.median(samples['b']))
out=dict(affinity=sorted(os.sched_getaffinity(0)),platform=platform.platform(),base={p.name:v.sha(p.read_bytes()) for p in Path(base.__file__).parent.iterdir() if p.suffix in (".so",".hpp",".py")},candidate={p.name:v.sha(p.read_bytes()) for p in Path(trial.__file__).parent.iterdir() if p.suffix in (".so",".hpp",".py")},base_core=base.__file__,candidate_core=trial.__file__,cases=[])
with tempfile.TemporaryDirectory() as d:
    for name,key,digest in v.DATASETS:
        rows=v.load(Path('../rowfox-work/fixtures'),name,key,digest)
        for ext in ('csv','json'):
            a,b=[Path(d)/(x+'.'+ext) for x in ('a','b')];v.write(a,rows)
            for order in ('ordered','shuffled'):
                for scenario in v.SCENARIOS:
                    right=v.mutate(rows,key,scenario,order);v.write(b,right)
                    expected={'status':'INVALID'} if scenario=='duplicate-key' else v.report(rows,right,key,list(rows[0]),v.sha(a.read_bytes()),v.sha(b.read_bytes()))
                    out['cases'].append(dict(id='/'.join((name,ext,order,scenario)),**pair(a,b,key,expected)))
        print('ordinary',name,'complete',flush=True)
    for name,key,digest in v.DATASETS[1:]:
        raw=(Path('../rowfox-work/fixtures')/(name+'0.csv')).read_bytes();assert v.sha(raw)==digest
        rows=list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True))
        if name=='airport-codes':rows=random.Random(1401).sample(rows,20000)
        rows.sort(key=lambda x:x[key])
        for ext in ('csv','json'):
            a,b=[Path(d)/(x+'.'+ext) for x in ('a','b')];v.write(a,rows)
            for order in ('ordered','shuffled'):
                for scenario in ('same','edit-100','mixed'):
                    right=v.mutate(rows,key,scenario,order);v.write(b,right)
                    expected=v.report(rows,right,key,list(rows[0]),v.sha(a.read_bytes()),v.sha(b.read_bytes()))
                    c=dict(id='/'.join(('large',name,ext,order,scenario)),**pair(a,b,key,expected,7,1));out['cases'].append(c);print(c['id'],round(c['ratio'],3),round(c['aa'],3),flush=True)
Path('lazyall-ab.json').write_text(json.dumps(out,indent=2)+'\n')
small=[c for c in out['cases'] if not c['id'].startswith('large/')]
print('cases',len(out['cases']),'ordinary below .95',sum(c['ratio']<.95 for c in small),'A/A below .95',sum(c['aa']<.95 for c in small),flush=True)
