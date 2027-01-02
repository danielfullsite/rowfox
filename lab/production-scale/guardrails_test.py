from pathlib import Path
import hashlib,json,os,signal,subprocess,tempfile,time,shutil,resource
R=Path(__file__).resolve().parent; exe=R/'native_partition_prototype'; results=[]
W=Path(os.environ.get('ROWFOX_BENCH_WORKDIR',str(R/'test-work')));W.mkdir(parents=True,exist_ok=True)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def run(a,b,spill,args=(),child_limit=None):
 p=subprocess.run([str(exe),str(a),str(b),str(spill),*map(str,args)],capture_output=True,text=True,timeout=30,preexec_fn=child_limit);return p.returncode,json.loads(p.stdout),p.stderr.strip()
def clean(spill):return list(spill.iterdir())==[]
with tempfile.TemporaryDirectory(dir=W,prefix='rowfox-guard-') as t:
 d=Path(t);a=d/'a.csv';b=d/'b.csv';spill=d/'spill';spill.mkdir();a.write_text('id,amount,region\n000000002,10,MX\n000000001,20,MX\n');b.write_text('id,amount,region\n000000001,20,MX\n000000002,10,MX\n');h=[sha(a),sha(b)]
 cases=[('valid_reordered',[],0),('spill_budget_preflight',['--max-spill-bytes',1],2),('free_space_reserve',['--min-free-bytes',shutil.disk_usage(spill).free+1],2),('partition_byte_cap',['--max-partition-bytes',10],2),('negative_budget',['--max-spill-bytes','-1'],2),('zero_partition_budget',['--max-partition-bytes',0],2),('unknown_option',['--something',1],2)]
 for name,args,ex in cases:
  rc,r,e=run(a,b,spill,args);assert rc==ex and clean(spill) and [sha(a),sha(b)]==h,(name,rc,r,e,list(spill.iterdir()));results.append({'case':name,'expected_exit':ex,'observed_exit':rc,'cleaned':True,'inputs_unchanged':True,'reason':e or r['status']});print(name,rc,e,flush=True)
 # Reproduce the reviewer's constrained-process limit without changing the parent/host limit.
 def low_fds():resource.setrlimit(resource.RLIMIT_NOFILE,(1024,resource.getrlimit(resource.RLIMIT_NOFILE)[1]))
 for binary,expected in [('native_partition_2048',0),('native_partition_prototype',0)]:
  p=subprocess.run([str(R/binary),str(a),str(b),str(spill)],capture_output=True,text=True,preexec_fn=low_fds);assert p.returncode==expected and clean(spill) and [sha(a),sha(b)]==h
  results.append({'case':binary+'_under_1024_fds','expected_exit':expected,'observed_exit':p.returncode,'cleaned':True,'inputs_unchanged':True,'reason':p.stderr.strip() or 'PASS'});print(binary,'under 1024 fds',p.returncode,flush=True)
 # The 100M harness must reject before creating its large fixture when its descriptor budget is too low.
 def very_low_fds():resource.setrlimit(resource.RLIMIT_NOFILE,(16,resource.getrlimit(resource.RLIMIT_NOFILE)[1]))
 p=subprocess.run([os.sys.executable,str(R/'massive_audit.py')],capture_output=True,text=True,env={**os.environ,'ROWFOX_BENCH_WORKDIR':str(spill)},preexec_fn=very_low_fds);assert p.returncode!=0 and 'before fixture generation' in p.stderr and clean(spill)
 results.append({'case':'massive_harness_preflight_16_fds','expected_exit':'nonzero','observed_exit':p.returncode,'cleaned':True,'inputs_unchanged':True,'reason':p.stderr.strip()});print('massive fixture preflight low FDs PASS',flush=True)
 # Generate large synthetic source and candidate via the provided fixture generator. No global cache changes.
 gen=R/'make_massive_fixture';assert gen.is_file();subprocess.run([str(gen),'11000000',str(a),str(b)],check=True);h=[sha(a),sha(b)]
 for sig in (signal.SIGINT,signal.SIGTERM):
  p=subprocess.Popen([str(exe),str(a),str(b),str(spill)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
  deadline=time.monotonic()+15;seen=False
  while time.monotonic()<deadline and p.poll() is None:
   roots=list(spill.glob('rowfox-spill-*'))
   if roots and any(x.is_file() and x.stat().st_size>0 for x in roots[0].glob('*.csv')):seen=True;break
   time.sleep(0.005)
  if not seen:
   p.terminate();o,e=p.communicate(timeout=10);raise AssertionError(('spill not observed before signal',sig,o,e))
  p.send_signal(sig);o,e=p.communicate(timeout=20);r=json.loads(o);assert p.returncode==2 and r['status']=='INVALID' and clean(spill) and [sha(a),sha(b)]==h,(sig,p.returncode,o,e,list(spill.iterdir()))
  results.append({'case':sig.name+'_during_spill','expected_exit':2,'observed_exit':p.returncode,'cleaned':True,'inputs_unchanged':True,'spill_started':True,'reason':e.strip()});print(sig.name,'clean',flush=True)
 def memory_limit():
  current,hard=resource.getrlimit(resource.RLIMIT_AS);target=256*1024*1024
  if hard!=resource.RLIM_INFINITY and hard<target:raise ValueError('hard address-space ceiling below test limit')
  resource.setrlimit(resource.RLIMIT_AS,(target,hard))
 rc,r,e=run(a,b,spill,child_limit=memory_limit);assert rc==1 and r['changed_rows']==1 and r['source_rows']==r['candidate_rows']==r['matched_rows']==11_000_000 and [r['source_sha256'],r['candidate_sha256']]==h and clean(spill)
 results.append({'case':'11m_full_guarded_run_with_256_mib_address_space','expected_exit':1,'observed_exit':rc,'cleaned':True,'inputs_unchanged':True,'raw':r,'child_rlimit_as_bytes':256*1024*1024});print('11M complete',r,flush=True)
report={'scope':'Experimental Linux native fixed-schema prototype, controlled synthetic files. Disk-space check is not an OS quota and can race with other writers; no SIGKILL guarantee; partition-byte cap does not equal RSS ceiling; child RLIMIT_AS is a virtual-address hard test, not a CLI max-memory implementation; full RFC-4180 parser, MCP operator limits and production integration not implemented. All signals sent only to child test processes. No global page-cache drop.', 'total':len(results),'passed':len(results),'results':results};(R/'artifacts').mkdir(exist_ok=True);(R/'artifacts'/'guardrails-results.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS',len(results),'/',len(results),flush=True)

