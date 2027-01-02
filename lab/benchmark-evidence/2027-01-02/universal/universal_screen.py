"""Fixed large airport and VIX JSON full-report screen, separate package paths."""
import argparse,csv,io,importlib,importlib.util,json,os,random,statistics,sys,tempfile,time
from pathlib import Path
from lab import rowfox_benchmark as v
from lab.rowfox_benchmark_v2 import polars_report
import polars as pl
p=argparse.ArgumentParser();p.add_argument('--candidate',action='append',required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--trials',type=int,default=11);p.add_argument('--all',action='store_true');args=p.parse_args()
def load(folder,tag):
    root=Path(folder,'rowfox').resolve()
    spec=importlib.util.spec_from_file_location(tag,root/'__init__.py',submodule_search_locations=[str(root)])
    pkg=importlib.util.module_from_spec(spec);sys.modules[tag]=pkg;spec.loader.exec_module(pkg)
    c=importlib.import_module(tag+'.core');assert Path(c.__file__).resolve()==root/'core.py'
    return c
folders=['combined-duplicate-isolated-candidate',*args.candidate]
cores={k:load(k,'rowfox_variant_'+str(i)) for i,k in enumerate(folders)}
def call(c,a,b,key):
    try:return c.compare_files(a,b,key,[])
    except c.InvalidInput:return {'status':'INVALID'}
out={'trials':args.trials,'affinity':sorted(os.sched_getaffinity(0)),'polars':pl.__version__,'fingerprints':{k:{p.name:v.sha(p.read_bytes()) for p in Path(c.__file__).parent.iterdir() if p.suffix in ('.so','.hpp','.cpp','.py')} for k,c in cores.items()},'cases':[]}
rng=random.Random(1882)
with tempfile.TemporaryDirectory() as d:
    a,b=(Path(d)/x for x in ('a.json','b.json'))
    for name,key,digest in v.DATASETS[1 if args.all else 2:]:
        raw=(Path('rowfox-work/fixtures')/(name+'0.csv')).read_bytes();assert v.sha(raw)==digest
        rows=list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True))
        if name=='airport-codes':rows=random.Random(1401).sample(rows,20000)
        rows.sort(key=lambda x:x[key]);header=list(rows[0]);v.write(a,rows)
        for order in ('ordered','shuffled'):
            for scenario in ('same','edit-100','mixed','duplicate-key'):
                right=v.mutate(rows,key,scenario,order);v.write(b,right)
                expected={'status':'INVALID'} if scenario=='duplicate-key' else v.report(rows,right,key,header,v.sha(a.read_bytes()),v.sha(b.read_bytes()))
                funcs={k:(lambda c=c:call(c,a,b,key)) for k,c in cores.items()};funcs['polars']=lambda:polars_report(a,b,key,header,pl)
                samples={k:[] for k in funcs}
                for i in range(-1,args.trials):
                    order_=list(funcs);rng.shuffle(order_)
                    for k in order_:
                        start=time.perf_counter_ns();got=funcs[k]();elapsed=(time.perf_counter_ns()-start)/1e6
                        assert got==expected,(name,order,scenario,k)
                        if i>=0:samples[k].append(elapsed)
                med={k:statistics.median(s) for k,s in samples.items()}
                c={'id':'/'.join((name,'json',order,scenario)),'input_bytes':[a.stat().st_size,b.stat().st_size],'report_sha256':v.sha(json.dumps(expected,sort_keys=True,ensure_ascii=False).encode()),'samples_ms':samples,'medians_ms':med}
                out['cases'].append(c);print(c['id'],{k:round(x,2) for k,x in med.items()},flush=True)
args.output.write_text(json.dumps(out,indent=2)+'\n')
