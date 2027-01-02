from pathlib import Path
import tempfile,subprocess,sys,hashlib,json,math,os,statistics
R=Path(__file__).resolve().parent;O=R/'artifacts';O.mkdir(exist_ok=True);W=Path(os.environ.get('ROWFOX_BENCH_WORKDIR',str(R/'benchmark-work')));W.mkdir(parents=True,exist_ok=True);n=11_000_000;m=7;assert math.gcd(n,m)==1
exe=R/'native_partition_prototype'
def run(a,b,d):
 p=subprocess.run([str(exe),str(a),str(b),str(d)],capture_output=True,text=True);return p.returncode,json.loads(p.stdout),p.stderr.strip()
def sha(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
with tempfile.TemporaryDirectory(dir=W,prefix='rowfox-native-scale-') as t:
 d=Path(t);a=d/'source.csv';b=d/'shuffled.csv'
 with a.open('wb',buffering=1024*1024) as af,b.open('wb',buffering=1024*1024) as bf:
  af.write(b'id,amount,region\n');bf.write(b'id,amount,region\n')
  for i in range(0,n,10000):
   af.write(''.join(f'{j+1:09d},100.00,MX\n' for j in range(i,min(n,i+10000))).encode())
   keys=[(j*m)%n+1 for j in range(i,min(n,i+10000))];bf.write(''.join(f'{k:09d},{"101.00" if k==n//2 else "100.00"},MX\n' for k in keys).encode())
 hashes=[sha(a),sha(b)];size=[a.stat().st_size,b.stat().st_size]; print('fixture',n,size,hashes,flush=True)
 expected=['818a6e054ada0aa51ae5ab73ac2cbea25d93767a4daa0dddb208c8c8d866d218','8115057ecc7b9f7ede69683fc2782b620fd314e5e9b69926ea25ed1ddd643e49'];assert hashes==expected
 samples=[]
 for i in range(3):
  ex,r,e=run(a,b,d);print('trial',i+1,ex,r,flush=True);assert ex==1 and r['source_rows']==r['candidate_rows']==r['matched_rows']==n and r['changed_rows']==1 and r['missing_rows']==r['added_rows']==0 and [r['source_sha256'],r['candidate_sha256']]==hashes,(ex,r,e);samples.append(r)
 controls=[]
 items=[('valid reorder','000000001,10,MX\n000000002,20,MX\n','000000002,20,MX\n000000001,10,MX\n',0),('valid no final newline','000000001,10,MX\n','000000001,10,MX',0),('duplicate source','000000001,10,MX\n000000002,20,MX\n000000001,10,MX\n','000000001,10,MX\n',2),('duplicate candidate','000000001,10,MX\n','000000002,20,MX\n000000002,20,MX\n',2),('missing/added','000000001,10,MX\n','000000002,10,MX\n',1),('malformed width','000000001,10,MX,x\n','000000001,10,MX\n',2),('invalid quoted field','000000001,"10",MX\n','000000001,10,MX\n',2),('invalid embedded NUL','000000001,10,M\x00X\n','000000001,10,MX\n',2),('unsupported unicode','000000001,10,España\n','000000001,10,MX\n',2),('overlong record','000000001,'+'x'*300000+',MX\n','000000001,10,MX\n',2),('skew over row cap','000000001,10,MX\n'*100001,'000000001,10,MX\n',2),('skew over byte cap',''.join(f'{1+i*256:09d},'+('x'*100000)+','+('y'*100000)+'\n' for i in range(100)),'000000001,10,MX\n',2)]
 for title,x,y,ex in items:
  a.write_text('id,amount,region\n'+x,encoding='utf8');b.write_text('id,amount,region\n'+y,encoding='utf8');rc,rr,err=run(a,b,d);assert rc==ex,(title,rc,rr,err)
  if title=='missing/added':assert rr['missing_rows']==rr['added_rows']==1
  controls.append({'case':title,'expected':ex,'actual':rc,'reason':err if err else rr['status']})
 report={'scope':'C++17 isolated algorithm experiment on 11M-row synthetic fixed-schema, disordered candidate, exact text; ext4 local files may be OS cached. Three runs on same two files, one host, not cold-disk benchmark. No comparison against DuckDB or Polars (install blocked). Native algorithm not integrated in Rowfox. Prototype rejects unsupported formats, limits skew by both rows and bytes; no guarantee of arbitrary 10+ GB support. Process RSS excludes OS cache.','files_bytes':size,'median_seconds':statistics.median(x['time_seconds'] for x in samples),'median_peak_rss_mib':statistics.median(x['peak_rss_mib'] for x in samples),'samples':samples,'controls':controls};(O/'native-partition-results.json').write_text(json.dumps(report,indent=2)+'\n');print('MEDIAN',report['median_seconds'],report['median_peak_rss_mib'],'controls',len(controls),flush=True)
