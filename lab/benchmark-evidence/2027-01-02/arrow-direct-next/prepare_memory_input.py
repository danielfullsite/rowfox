"""Independent process RSS screen (includes imports; not engine-only)."""
import argparse,csv,io,json,random,resource,time
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--dir',type=Path,required=True);p.add_argument('--method',choices=('prepare','rowfox','polars'),required=True);p.add_argument('--scenario',default='mixed');a=p.parse_args()
if a.method=='prepare':
    from lab import rowfox_benchmark as v
    a.dir.mkdir(exist_ok=True)
    name,key,digest=v.DATASETS[2]
    raw=(Path('rowfox-work/fixtures')/(name+'0.csv')).read_bytes();assert v.sha(raw)==digest
    rows=random.Random(1401).sample(list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True)),20000);rows.sort(key=lambda x:x[key])
    v.write(a.dir/'a.json',rows)
    expected={}
    for scenario in ('same','mixed','edit-100'):
        right=v.mutate(rows,key,scenario,'shuffled');b=a.dir/(scenario+'.json');v.write(b,right)
        report=v.report(rows,right,key,list(rows[0]),v.sha((a.dir/'a.json').read_bytes()),v.sha(b.read_bytes()))
        expected[scenario]=v.sha(json.dumps(report,sort_keys=True,ensure_ascii=False).encode())
    (a.dir/'manifest.json').write_text(json.dumps({'header':list(rows[0]),'expected':expected,'key':key}))
else:
    import hashlib
    manifest=json.loads((a.dir/'manifest.json').read_text());x=a.dir/'a.json';y=a.dir/(a.scenario+'.json')
    if a.method=='rowfox':
        from rowfox import core
        def run():return core.compare_files(x,y,manifest['key'],[])
    else:
        import polars as pl
        from lab.rowfox_benchmark_v2 import polars_report
        def run():return polars_report(x,y,manifest['key'],manifest['header'],pl)
    before=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss;start=time.perf_counter()
    r=run();elapsed=time.perf_counter()-start;after=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    digest=hashlib.sha256(json.dumps(r,sort_keys=True,ensure_ascii=False).encode()).hexdigest();assert digest==manifest['expected'][a.scenario]
    print(json.dumps({'method':a.method,'scenario':a.scenario,'start_peak_kib':before,'end_peak_kib':after,'peak_growth_kib':after-before,'seconds':elapsed,'report_sha256':digest}))
