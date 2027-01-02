from pathlib import Path
import tempfile,subprocess,sys,hashlib,json,os,shutil,time,resource
R=Path(__file__).resolve().parent;O=R/'artifacts';O.mkdir(exist_ok=True);W=Path(os.environ.get('ROWFOX_BENCH_WORKDIR',str(R/'benchmark-work')));W.mkdir(parents=True,exist_ok=True);n=100_000_000
# 4 GB inputs + 4 GB spill, require 10 GB free instead of risking disk exhaustion.
soft,_=resource.getrlimit(resource.RLIMIT_NOFILE)
if soft!=resource.RLIM_INFINITY and soft<64:raise SystemExit('insufficient file descriptor budget (need >=64) before fixture generation')
if shutil.disk_usage(W).free<10_000_000_000:raise SystemExit('insufficient scratch space before fixture generation')
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
with tempfile.TemporaryDirectory(dir=W,prefix='rowfox-100m-proof-') as t:
 d=Path(t);a=d/'a.csv';b=d/'b.csv';ts=time.perf_counter();subprocess.run([str(R/'make_massive_fixture'),str(n),str(a),str(b)],check=True);sizes=[a.stat().st_size,b.stat().st_size]
 assert sizes==[2_000_000_017,2_000_000_017];print('Generated 100M x2, sizes',sizes,'seconds',round(time.perf_counter()-ts,3),flush=True)
 expected=[sha(a),sha(b)];print('Independent hashes',expected,flush=True)
 p=subprocess.run([str(R/'native_partition_2048'),str(a),str(b),str(d)],capture_output=True,text=True);print('Native result',p.returncode,p.stdout,p.stderr,flush=True);r=json.loads(p.stdout);assert p.returncode==1 and r['source_rows']==r['candidate_rows']==r['matched_rows']==n and r['changed_rows']==1 and r['missing_rows']==r['added_rows']==0 and [r['source_sha256'],r['candidate_sha256']]==expected
 report={'scope':'Single synthetic 100M records per file, fixed literal schema, stride-7 candidate (six adjacent descents, not uniformly shuffled). Two 2 GB files, partition 4 GB, OS caching not controlled; 2048-bucket build, 16 KiB bounded write buffers and one concurrent spill output. RSS process only. No competitor comparison, not released Rowfox, no 10+ GB input tested.','soft_fd_limit':soft,'files_bytes':sizes,'expected_changed':1,'independent_sha256':expected,'result':r};(O/'massive-results.json').write_text(json.dumps(report,indent=2)+'\n');print('100M verified',flush=True)

