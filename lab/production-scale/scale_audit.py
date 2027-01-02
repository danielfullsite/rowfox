from pathlib import Path
import sys,tempfile,subprocess,hashlib,json,time,os,re,shutil
R=Path(__file__).resolve().parent;O=R/'artifacts';O.mkdir(exist_ok=True);results=[]

def fixture(a,b,n,changed):
    with a.open('wb',buffering=1024*1024) as af,b.open('wb',buffering=1024*1024) as bf:
        af.write(b'id,amount,region\n');bf.write(b'id,amount,region\n')
        for i in range(1,n+1,10000):
            rows=[f'{j:09d},100.00,MX\n' for j in range(i,min(n+1,i+10000))];data=''.join(rows).encode();af.write(data)
            if i<=changed<i+len(rows): rows[changed-i]=f'{changed:09d},101.00,MX\n';bf.write(''.join(rows).encode())
            else:bf.write(data)

def cmd(args):
    wrapper='import resource,runpy,sys; mode,target,*tail=sys.argv[1:]; sys.argv=[target,*tail]\ntry: runpy.run_module(target,run_name="__main__") if mode=="module" else runpy.run_path(target,run_name="__main__")\nfinally: print("RSS_KIB="+str(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),file=sys.stderr)'
    tail=args[1:]; mode='module' if tail[0]=='-m' else 'script'; target=tail[1] if mode=='module' else tail[0]; rest=tail[2:] if mode=='module' else tail[1:]
    start=time.perf_counter();p=subprocess.run([sys.executable,'-c',wrapper,mode,target,*rest],cwd=R,env={**os.environ,'PYTHONPATH':str(R.parents[1])},capture_output=True,text=True);elapsed=time.perf_counter()-start
    try:r=json.loads(p.stdout)
    except ValueError:r={'status':'INVALID','error_output':p.stdout[:500]}
    m=re.search(r'RSS_KIB=(\d+)',p.stderr);return {'exit':p.returncode,'wall_seconds':round(elapsed,4),'peak_rss_mib':round(int(m.group(1))/1024,3) if m else None, 'result':r,'stderr':p.stderr[-250:]}

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

with tempfile.TemporaryDirectory(prefix='scale-fixture-',dir='/tmp') as d:
    a,b=Path(d)/'original.csv',Path(d)/'candidate.csv'
    for n in (1_000_000,11_000_000):
        changed=n//2;fixture(a,b,n,changed);sizes=[p.stat().st_size for p in (a,b)];hashes=[sha(a),sha(b)]
        print('Generated',n,sizes,flush=True)
        stream=cmd([sys.executable,'sorted_stream_prototype.py',str(a),str(b)]);print('stream',n,stream,flush=True)
        s=stream['result'];assert stream['exit']==1 and s['source_rows']==s['candidate_rows']==n and s['matched_rows']==n and s['changed_rows']==1 and not s['missing_rows'] and not s['added_rows'] and [s['source_sha256'],s['candidate_sha256']]==hashes
        native=cmd([sys.executable,'-m','rowfox','gate',str(a),str(b),'--key','id','--engine','native','--json']);print('native',n,native,flush=True)
        if n==1_000_000:
            assert native['exit']==1 and native['result']['changed_rows']==1 and native['result']['source_rows']==n
        else:assert native['exit']==2,(n,native)
        results.append({'rows_per_file':n,'bytes_per_file':sizes,'expected_changed':1,'source_hashes':hashes,'prototype':stream,'current_native_gate':native})
    # small negative controls on same separate paths; stable literal keys and exact width required.
    controls=[]
    for n,x,y,expected in [('valid',b'id,amount,region\n000000001,10,MX\n',b'id,amount,region\n000000001,10,MX\n',0),('duplicate',b'id,amount,region\n000000001,10,MX\n000000001,10,MX\n',b'id,amount,region\n000000001,10,MX\n',2),('unordered',b'id,amount,region\n000000002,10,MX\n000000001,10,MX\n',b'id,amount,region\n000000001,10,MX\n',2),('malformed',b'id,amount,region\n000000001,10,MX,extra\n',b'id,amount,region\n000000001,10,MX\n',2),('missing_add',b'id,amount,region\n000000001,10,MX\n',b'id,amount,region\n000000002,10,MX\n',1)]:
        a.write_bytes(x);b.write_bytes(y);r=cmd([sys.executable,'sorted_stream_prototype.py',str(a),str(b)]);assert r['exit']==expected,(n,r);controls.append({'case':n,'exit':r['exit'],'expected':expected})
report={'source_checkout':'7b45cf15389d400f70cb384cc03fd5a051e9cd1f','scope':'Synthetic sorted CSV records, two literal value columns, one deliberate changed amount. One run per size, tmpfs filesystem, process RSS excludes kernel page cache and ram-backed fixture storage. No external engine, disk spill, arbitrary-order support, or tens of GB test, no production claim. Native compiled exact source.', 'measurements':results,'controls':controls};(O/'scale-results.json').write_text(json.dumps(report,indent=2)+'\n');print('verified',len(results),'scale pairs and',len(controls),'controls',flush=True)
