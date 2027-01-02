from pathlib import Path
import tempfile,subprocess,sys,hashlib,json,math,os
R=Path(__file__).resolve().parent;O=R/'artifacts';O.mkdir(exist_ok=True);W=Path(os.environ.get('ROWFOX_BENCH_WORKDIR',str(R/'benchmark-work')));W.mkdir(parents=True,exist_ok=True);n=11_000_000;m=7;assert math.gcd(n,m)==1
with tempfile.TemporaryDirectory(dir=W,prefix='rowfox-scale-proof-') as t:
 d=Path(t);a=d/'source.csv';b=d/'shuffled.csv'
 with a.open('wb',buffering=1024*1024) as af,b.open('wb',buffering=1024*1024) as bf:
  af.write(b'id,amount,region\n');bf.write(b'id,amount,region\n')
  for i in range(0,n,10000):
   af.write(''.join(f'{j+1:09d},100.00,MX\n' for j in range(i,min(n,i+10000))).encode())
   keys=[(j*m)%n+1 for j in range(i,min(n,i+10000))];bf.write(''.join(f'{k:09d},{"101.00" if k==n//2 else "100.00"},MX\n' for k in keys).encode())
 print('Generated disk files',n,a.stat().st_size,b.stat().st_size,flush=True)
 p=subprocess.run([sys.executable,'partitioned_prototype.py',str(a),str(b),str(d)],cwd=R,capture_output=True,text=True);r=json.loads(p.stdout);print('result',p.returncode,r,flush=True)
 def sha(path):
  with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
 assert p.returncode==1 and r['source_rows']==r['candidate_rows']==n and r['matched_rows']==n and r['changed_rows']==1 and r['missing_rows']==r['added_rows']==0 and [r['source_sha256'],r['candidate_sha256']]==[sha(a),sha(b)]
 controls=[]
 for title,x,y,ex in [('valid reorder','000000001,10,MX\n000000002,20,MX\n','000000002,20,MX\n000000001,10,MX\n',0),('duplicate across input','000000001,10,MX\n000000002,20,MX\n000000001,10,MX\n','000000001,10,MX\n',2),('missing/added','000000001,10,MX\n','000000002,10,MX\n',1),('malformed width','000000001,10,MX,x\n','000000001,10,MX\n',2),('skew over cap','000000001,10,MX\n'*100001,'000000001,10,MX\n',2)]:
  a.write_text('id,amount,region\n'+x);b.write_text('id,amount,region\n'+y);p=subprocess.run([sys.executable,'partitioned_prototype.py',str(a),str(b),str(d)],cwd=R,capture_output=True,text=True);assert p.returncode==ex,(title,p.stdout);controls.append({'case':title,'expected':ex,'exit':p.returncode})
 report={'scope':'One controlled synthetic 11M-row disordered fixture on ext4-backed temporary workspace. Input files are 220,000,017 bytes each; partition files on disk, may be OS-cached. RSS process only. No DuckDB or Polars installed; not a competitive result, no 10+ GB run. Bounded schema prototype; no production engine claim.','exit':1,'result':r,'source_rows':n,'files_bytes':[220000017,220000017],'controls':controls};(O/'partition-results.json').write_text(json.dumps(report,indent=2)+'\n');print('Verified 11M disordered +',len(controls),'controls',flush=True)
