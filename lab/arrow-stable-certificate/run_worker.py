"""Identical worker isolation for each engine; verify native path was exercised."""
import argparse,hashlib,json,os,platform,runpy,sys
from pathlib import Path
import pyarrow as pa
import direct_arrow_v2 as engine
import _arrow_crc,_arrow_match
pa.set_cpu_count(1);pa.set_io_thread_count(1)
p=argparse.ArgumentParser(add_help=False);p.add_argument('--output',type=Path,required=True);p.add_argument('--method',required=True);a,_=p.parse_known_args()
assert engine._arrow_match is _arrow_match and engine._arrow_crc is _arrow_crc
counts={'match_calls':0,'match_native':0,'match_probe_fallbacks':0,'crc_calls':0}
old_match=_arrow_match.match;old_mixed=_arrow_match.match_mixed;old_route=_arrow_crc.route
counts["mixed_calls"]=0;counts["mixed_native"]=0
def match(*args):
    counts['match_calls']+=1
    out=old_match(*args)
    if out is None:counts['match_probe_fallbacks']+=1
    else:counts['match_native']+=1
    return out
def match_mixed(*args):
    counts["mixed_calls"]+=1;counts["match_calls"]+=1
    out=old_mixed(*args)
    if out is None:counts["match_probe_fallbacks"]+=1
    else:counts["match_native"]+=1;counts["mixed_native"]+=1
    return out
def route(*args):
    counts['crc_calls']+=1
    return old_route(*args)
_arrow_match.match=match;_arrow_match.match_mixed=match_mixed;_arrow_crc.route=route
runpy.run_path(str(Path(__file__).with_name('file_workload.py')),run_name='__main__')
r=json.loads(a.output.read_text())
assert counts['crc_calls']>0,'Missing native CRC calls'
if a.method=='rowfox':assert counts['match_native']>0 and counts['match_calls']==counts['match_native']+counts['match_probe_fallbacks'],'Missing native exact matching'
r['native_counts']=counts
r['thread_limits']={'arrow_cpu':pa.cpu_count(),'arrow_io':pa.io_thread_count(),'POLARS_MAX_THREADS':os.environ.get('POLARS_MAX_THREADS'),'OMP_NUM_THREADS':os.environ.get('OMP_NUM_THREADS'),'OPENBLAS_NUM_THREADS':os.environ.get('OPENBLAS_NUM_THREADS')}
r['binary_sha256']={x.__name__:hashlib.sha256(Path(x.__file__).read_bytes()).hexdigest() for x in (_arrow_crc,_arrow_match)}
a.output.write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps({'worker_validation':r},ensure_ascii=False),flush=True)
