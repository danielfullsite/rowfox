"""Experimental disk-partition reconciliation for fixed literal CSV schema.
Not the released Rowfox engine. No locale coercion. Exact key equality, not hashing as proof.
Bounded bucket size; abort on skew, malformed input or duplicate IDs. Data stays local.
"""
from pathlib import Path
from contextlib import ExitStack
import csv,hashlib,json,resource,sys,tempfile,time
B=256; LIMIT=100_000; HEADER=['id','amount','region'];csv.field_size_limit(131072)

def file_sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def split(path,root,side):
    counts=[0]*B;n=0
    with ExitStack() as stack:
        files=[stack.enter_context((root/f'{side}-{i:03}.csv').open('w',newline='',encoding='utf8')) for i in range(B)]
        writers=[csv.writer(f,lineterminator='\n') for f in files]
        src=stack.enter_context(path.open('r',encoding='utf-8-sig',newline=''));r=csv.reader(src,strict=True)
        if next(r,None)!=HEADER:raise ValueError('unsupported header')
        for v in r:
            if len(v)!=3 or len(v[0])!=9 or not v[0].isascii() or not v[0].isdecimal():raise ValueError('invalid key or width')
            i=int(v[0])%B;counts[i]+=1;n+=1
            if counts[i]>LIMIT:raise ValueError('bucket exceeds bounded memory admission')
            writers[i].writerow(v)
    if not n:raise ValueError('empty input')
    return n,max(counts)

def read_bucket(p):
    table={}
    with p.open('r',encoding='utf8',newline='') as f:
        for k,*v in csv.reader(f,strict=True):
            if k in table:raise ValueError('duplicate key')
            table[k]=tuple(v)
    return table

def compare(a,b,work):
    start=time.perf_counter();before=[(p.stat().st_size,p.stat().st_mtime_ns) for p in (a,b)];hashes=[file_sha(a),file_sha(b)]
    with tempfile.TemporaryDirectory(dir=work,prefix='rowfox-partitions-') as d:
        root=Path(d);na,ma=split(a,root,'a');nb,mb=split(b,root,'b');spill=sum(x.stat().st_size for x in root.iterdir());matched=missing=added=changed=0
        for i in range(B):
            left=read_bucket(root/f'a-{i:03}.csv');right=read_bucket(root/f'b-{i:03}.csv')
            for key,values in left.items():
                if key not in right:missing+=1
                else:matched+=1;changed+=int(values!=right[key])
            added+=sum(key not in left for key in right)
            del left,right
    if any((p.stat().st_size,p.stat().st_mtime_ns)!=v for p,v in zip((a,b),before)):raise ValueError('changed inputs')
    return {'status':'FAIL' if missing or added or changed else 'PASS','source_rows':na,'candidate_rows':nb,'matched_rows':matched,'missing_rows':missing,'added_rows':added,'changed_rows':changed,'source_sha256':hashes[0],'candidate_sha256':hashes[1],'partition_count':B,'max_partition_rows':max(ma,mb),'partition_cap':LIMIT,'spill_bytes':spill,'time_seconds':round(time.perf_counter()-start,4),'peak_rss_mib':round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,3),'scope':'exact fixed-width ASCII key partitioning over literal values; stable local files required; process RSS excludes OS cache; not a full engine'}
if __name__=='__main__':
    try:r=compare(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]));print(json.dumps(r));raise SystemExit(1 if r['status']=='FAIL' else 0)
    except (ValueError,UnicodeError,csv.Error,OSError) as e:print(json.dumps({'status':'INVALID','reason':str(e)}));raise SystemExit(2)
