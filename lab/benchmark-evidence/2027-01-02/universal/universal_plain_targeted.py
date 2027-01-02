"""Fixed six previously losing JSON cases plus dense controls, paired full-report measurements."""
import sys,importlib.util,importlib,os,statistics,random,time,json,tempfile
from pathlib import Path
from lab import rowfox_benchmark as v
from lab.rowfox_benchmark_v2 import polars_report
import polars as pl
def loadcore(folder,tag):
    root=Path(folder,"rowfox").resolve()
    spec=importlib.util.spec_from_file_location(tag,root/"__init__.py",submodule_search_locations=[str(root)])
    pkg=importlib.util.module_from_spec(spec);sys.modules[tag]=pkg;spec.loader.exec_module(pkg)
    core=importlib.import_module(tag+".core")
    assert Path(core.__file__).resolve()==root/"core.py"
    return core
base=loadcore('combined-universal-compact-candidate','rowfox_base')
candidate=loadcore('combined-universal-all-candidate','rowfox_trial')
def call(c,a,b,key):
    try:return c.compare_files(a,b,key,[])
    except c.InvalidInput:return {"status":"INVALID"}
rng=random.Random(1701)
out={'affinity':sorted(os.sched_getaffinity(0)),'versions':{'polars':pl.__version__},'trials':21,'cases':[]}
with tempfile.TemporaryDirectory() as d:
    a,b=(Path(d)/x for x in ('a.json','b.json'))
    for name,key,digest in v.DATASETS:
        rows=v.load(Path('rowfox-work/fixtures'),name,key,digest);header=list(rows[0]);v.write(a,rows)
        for order in ('ordered','shuffled'):
            for scenario in ('duplicate-key','edit-100','dense-same-length','same'):
                right=v.mutate(rows,key,scenario,order);v.write(b,right)
                expected={'status':'INVALID'} if scenario=='duplicate-key' else v.report(rows,right,key,header,v.sha(a.read_bytes()),v.sha(b.read_bytes()))
                funcs={'baseline':lambda:call(base,a,b,key),'candidate':lambda:call(candidate,a,b,key),'polars':lambda:polars_report(a,b,key,header,pl)}
                samples={k:[] for k in funcs}
                for i in range(-2,21):
                    names=list(funcs);rng.shuffle(names)
                    for k in names:
                        t=time.perf_counter_ns()
                        for _ in range(3):got=funcs[k]()
                        elapsed=(time.perf_counter_ns()-t)/3e6
                        assert got==expected,(name,order,scenario,k)
                        if i>=0:samples[k].append(elapsed)
                med={k:statistics.median(s) for k,s in samples.items()}
                # Bootstrap paired trial medians; not a claim of external replication.
                ratios=[]
                for _ in range(2000):
                    idx=rng.choices(range(21),k=21)
                    ratios.append(statistics.median(samples['polars'][i] for i in idx)/statistics.median(samples['candidate'][i] for i in idx))
                entry={'id':'/'.join((name,order,scenario)),'samples_ms':samples,'medians_ms':med,'polars_speedup':med['polars']/med['candidate'],'improvement':med['baseline']/med['candidate'],'polars_lower95':sorted(ratios)[50]}
                out['cases'].append(entry);print(entry['id'],round(entry['polars_speedup'],3),round(entry['improvement'],3),round(entry['polars_lower95'],3),flush=True)
Path('world-benchmark-work/universal-plain-targeted.json').write_text(json.dumps(out,indent=2)+'\n')
