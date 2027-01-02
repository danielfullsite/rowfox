import os,sys,json,random,subprocess,tempfile
from pathlib import Path
import argparse
p=argparse.ArgumentParser();p.add_argument('--rows',type=int,default=1_000_000);p.add_argument('--trials',type=int,default=3);p.add_argument('--buckets',type=int,default=8);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
root=Path('world-benchmark-work').resolve();a.output.mkdir(exist_ok=True)
sys.path.insert(0,str(root/'arrow_file'))
from file_workload import prepare
rng=random.Random(1902)
methods=[('v2','arrow_file','rowfox'),('v3','arrow_file_opt','rowfox'),('v4','arrow_file_native','rowfox'),('polars','arrow_file','polars'),('duckdb','arrow_file','duckdb'),('pandas','arrow_file','pandas')]
results=[]
with tempfile.TemporaryDirectory(dir=root) as d:
    d=Path(d);files=d/'files';files.mkdir();scratch=d/'scratch';scratch.mkdir()
    _,_,prep=prepare(a.rows,files)
    for trial in range(a.trials):
        order=methods[:];rng.shuffle(order)
        for name,code,method in order:
            out=a.output/f'{trial}-{name}.json';log=a.output/f'{trial}-{name}.log'
            with log.open('w') as f:
                result=subprocess.run([sys.executable,str(root/code/'file_workload.py'),'--rows',str(a.rows),'--scratch',str(scratch),'--prepared',str(files),'--buckets',str(a.buckets),'--method',method,'--output',str(out)],stdout=f,stderr=subprocess.STDOUT)
            proof=json.loads(out.read_text()) if result.returncode==0 else None
            results.append(dict(trial=trial,method=name,returncode=result.returncode,proof=proof))
            print(trial,name,proof['end_to_end_seconds'] if proof else 'FAIL',flush=True)
            assert not list(scratch.iterdir())
            (a.output/'summary.json').write_text(json.dumps(dict(rows=a.rows,buckets=a.buckets,prepared=prep,results=results),indent=2)+'\n')
    assert all(r['proof'] for r in results) and len({r['proof']['report_sha256'] for r in results})==1
