import sys,tempfile,subprocess,resource,hashlib,json,pathlib,os
root=pathlib.Path(__file__).resolve().parent
n=int(sys.argv[1])
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
with tempfile.TemporaryDirectory(dir=root) as d:
    a,b=[pathlib.Path(d)/name for name in ('a.csv','b.csv')]
    subprocess.run([root/'fixture','gen',str(n),a,b],check=True)
    subprocess.run([root/'fixture','verify',str(n),a,b],check=True)
    hashes=[sha(a),sha(b)]
    p=subprocess.run([root/'generic_partition',a,b,d,'region','id'],capture_output=True,text=True,preexec_fn=lambda:resource.setrlimit(resource.RLIMIT_NOFILE,(64,64)))
    print('engine exit',p.returncode,p.stderr,flush=True)
    r=json.loads(p.stdout)
    assert p.returncode==1,r
    changes=(n+96)//97
    assert [r[k] for k in ('source_rows','candidate_rows','matched_rows','changed_rows','findings_total','missing_rows','added_rows')]==[n,n,n,changes,changes,0,0]
    assert [r['source_sha256'],r['candidate_sha256']]==hashes==[sha(a),sha(b)]
    ids=sorted(range(0,n,97),key=lambda i: (i%2,i))[:5000]
    expected=[dict(code='CHANGED_CELL',row=['é' if i%2 else 'A',f'{i:09d}'],field='value',expected='q,\n"é"' if i%100==0 else 'x',actual='y') for i in ids]
    assert r['findings']==expected
    assert sorted(os.listdir(d))==['a.csv','b.csv']
    r['oracle']='independent fixture validation, all row IDs and literals, hashes, counts and exact first 5000 findings'
    r['fd_limit']=64;r['n']=n
    (root/f'proof-{n}.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
    print({k:v for k,v in r.items() if k!='findings'},flush=True)
