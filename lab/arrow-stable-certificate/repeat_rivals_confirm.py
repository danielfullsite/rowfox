"""Fixed prepared files; fresh processes; each attempt is recorded before continuing."""
import argparse,hashlib,importlib.metadata,json,os,platform,random,shutil,subprocess,sys,tempfile,time
from pathlib import Path
from file_workload import prepare
import pyarrow as pa
HERE=Path(__file__).resolve().parent
METHODS=('rowfox','polars','duckdb','pandas')
EXPECTED_100M_FILES=['21179faeb974a43f3f578c10c43a5eefe5839ba1b0395afd8e587cf9714bc3f6','aa6c4cee311881ed9af5f14e1536b027cfb25bcbfb473b034e99fc1448f4411f']
EXPECTED_100M_REPORT='a785c29c6db623d6f309f98b7fae9a6093ae2b3dfb1ec217843f02337e75396c'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(path,data):
    pending=path.with_suffix('.tmp');pending.write_text(json.dumps(data,indent=2)+'\n');pending.replace(path)
def main():
    p=argparse.ArgumentParser();p.add_argument('--rows',type=int,required=True);p.add_argument('--buckets',type=int,default=128);p.add_argument('--trials',type=int,default=3);p.add_argument('--output',type=Path,required=True);p.add_argument('--block',type=int,required=True);a=p.parse_args()
    assert a.rows==100_000_000 and a.trials==2 and a.buckets==128 and 1<=a.block<=12
    assert a.trials>=1
    a.output=a.output.resolve();a.output.mkdir(parents=True,exist_ok=True)
    if hasattr(os,'sched_setaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    pa.set_cpu_count(1);pa.set_io_thread_count(1)
    frozen={}
    for line in (HERE/'FROZEN.sha256').read_text().splitlines():
        expected,name=line.split(maxsplit=1);name=name.strip();actual=sha(HERE/name);assert actual==expected,(name,actual,expected);frozen[name]=actual
    versions={k:importlib.metadata.version(k) for k in ('numpy','pyarrow','polars','duckdb','pandas')}
    first=list(METHODS);random.Random(1902).shuffle(first)
    offset=(a.block-1)%4;first=first[offset:]+first[:offset]
    results=[];report={'rows_per_file':a.rows,'buckets':a.buckets,'trials':a.trials,'platform':platform.platform(),'machine':platform.machine(),'processor':platform.processor(),'cpu_count':os.cpu_count(),'affinity':sorted(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None,'versions':versions,'python':sys.version,'frozen_sha256':frozen,'source_commit':os.environ.get('FROZEN_HEAD') or os.environ.get('GITHUB_SHA'),'methods':METHODS,'method_orders':[],'results':results,'status':'RUNNING','runner_block':a.block,'run_id':os.environ.get('GITHUB_RUN_ID'),'run_attempt':os.environ.get('GITHUB_RUN_ATTEMPT'),'runner_name':os.environ.get('RUNNER_NAME')}
    save(a.output/'summary.json',report)
    with tempfile.TemporaryDirectory(dir=os.environ.get('RUNNER_TEMP') or None) as d:
        root=Path(d);inputs=root/'inputs';inputs.mkdir();scratch=root/'scratch';scratch.mkdir()
        report['free_before_prepare_bytes']=shutil.disk_usage(root).free
        _,_,prep=prepare(a.rows,inputs);report['prepared']=prep;save(a.output/'summary.json',report);print('PREPARED',json.dumps(prep),flush=True)
        for trial in range(a.trials):
            # Deterministic rotation; never select trials according to results.
            order=first if trial==0 else list(reversed(first));report['method_orders'].append(order)
            for method in order:
                dest=a.output/f'trial-{trial+1}-{method}.json';log=a.output/f'trial-{trial+1}-{method}.log';started=time.monotonic()
                with log.open('w') as f:proc=subprocess.run([sys.executable,str(HERE/'run_worker.py'),'--rows',str(a.rows),'--scratch',str(scratch),'--prepared',str(inputs),'--buckets',str(a.buckets),'--method',method,'--output',str(dest)],stdout=f,stderr=subprocess.STDOUT)
                result=json.loads(dest.read_text()) if dest.exists() else None
                valid=proc.returncode==0 and result is not None and result.get('oracle')=='PASS' and result.get('rows_per_file')==a.rows and result.get('file_sha256')==list(prep['input_sha256'].values()) and result.get('native_counts',{}).get('crc_calls',0)>0
                if method=='rowfox':valid=valid and result.get('native_counts',{}).get('match_native',0)>0
                if a.rows==100_000_000:valid=valid and result.get('file_sha256')==EXPECTED_100M_FILES and result.get('report_sha256')==EXPECTED_100M_REPORT
                rec={'trial':trial+1,'method':method,'exit_code':proc.returncode,'valid':bool(valid),'elapsed_process_seconds':time.monotonic()-started,'proof':result,'log':log.name};results.append(rec);save(a.output/'summary.json',report);print('ATTEMPT',json.dumps(rec),flush=True)
                # No success may be inferred after a leaked/partially finished worker.
                if list(scratch.iterdir()):report['status']='BLOCK_SCRATCH';save(a.output/'summary.json',report);raise RuntimeError('Scratch leftover')
    valid=[r for r in results if r['valid']]
    ok=len(valid)==a.trials*len(METHODS) and len({r['proof']['report_sha256'] for r in valid})==1 and len({tuple(r['proof']['file_sha256']) for r in valid})==1
    report['status']='EXACT_PASS' if ok else 'BLOCK';report['speed_claim']='none; evaluate all paired trials after exactness, independently of status';save(a.output/'summary.json',report)
    assert ok,'Incomplete or nonidentical benchmark reports'
if __name__=='__main__':main()
