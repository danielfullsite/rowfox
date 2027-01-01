"""Isolated-process, interleaved timing across strict policy adapters.

Usage: python -m lab.competitive_speed --baseline /path/to/rowfox-0.4-checkout
Baseline is optional. No process startup in measured samples; peak RSS includes it.
"""
import argparse,json,os,platform,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def run(baseline=None,profile="repeated",sizes=None):
    rows=sizes or [5000,20000,45000];tools=['rowfox','pandas_exact','datacompy_strict','daff_strict','duckdb_strict']
    out=[]
    for n in rows:
        plan=[('new',ROOT,'rowfox')]
        if baseline:plan.insert(0,('old',Path(baseline).resolve(),'rowfox'))
        plan += [('competitor',ROOT,t) for t in tools if t!='rowfox']
        if n==20000:plan.reverse()
        for label,cwd,tool in plan:
            env=dict(os.environ)
            env['PYTHONPATH']=os.pathsep.join([str(cwd),str(ROOT),env.get('PYTHONPATH','')])
            try:
                proc=subprocess.run([sys.executable,'-m','lab.competitive','time','--tool',tool,'--rows',str(n),'--repeats','5','--profile',profile],cwd=cwd,env=env,capture_output=True,text=True,timeout=65)
                if proc.returncode:out.append({'label':label,'tool':tool,'rows':n,'error':proc.stderr[-400:]})
                else:out.append({'label':label,**json.loads(proc.stdout)})
            except subprocess.TimeoutExpired:out.append({'label':label,'tool':tool,'rows':n,'error':'65-second timeout; no result credited'})
            print(f"{label} {tool} {n}: {out[-1].get('median_ms',out[-1].get('error'))}",file=sys.stderr,flush=True)
    return {'profile':profile,'machine':{'system':platform.system(),'machine':platform.machine(),'python':platform.python_version()},'protocol':'Five measured warm iterations following one verified warm-up, one separate process per tool/size. Each pair has one injected changed numeric cell; NOAA-derived rows have unique synthetic keys. Unique profile replaces numeric fields with high-cardinality deterministic decimals. No concurrency from this harness. Peak process RSS includes imports and fixtures. Descriptive one-machine measurements, no universal speed claim.', 'results':out}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--baseline');p.add_argument('--profile',choices=['repeated','unique'],default='repeated');p.add_argument('--rows',type=int,nargs='+');args=p.parse_args()
    print(json.dumps(run(args.baseline,args.profile,args.rows),indent=2))
