"""Experimental sorted CSV reconciliation, not the Rowfox production engine.

Fixed CSV schema (id,amount,region), exact literal values, fixed-width ASCII IDs.
No arbitrary order, numeric normalization, compressed inputs, XLSX, or file mutation.
Requires stable files, no concurrency guarantee; use isolated snapshots.
"""
import csv, hashlib, json, sys, time, resource
from pathlib import Path

def fingerprint(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def checked_rows(reader):
    header=next(reader,None)
    if header!=['id','amount','region']: raise ValueError('unsupported header')
    prev=''; n=0
    for row in reader:
        if len(row)!=3:raise ValueError('malformed width')
        key=row[0]
        if len(key)!=9 or not key.isascii() or not key.isdecimal() or key<=prev:raise ValueError('nonunique, invalid or unordered key')
        prev=key;n+=1
        yield tuple(row)
    if not n: raise ValueError('empty input')

def compare(a,b):
    start=time.perf_counter(); initial=[(p.stat().st_size,p.stat().st_mtime_ns) for p in (a,b)]
    missing=added=changed=matched=na=nb=0
    hashes=[fingerprint(a),fingerprint(b)]
    with a.open(encoding='utf-8-sig',newline='') as af,b.open(encoding='utf-8-sig',newline='') as bf:
        xs=checked_rows(csv.reader(af,strict=True));ys=checked_rows(csv.reader(bf,strict=True));x=next(xs,None);y=next(ys,None)
        while x is not None or y is not None:
            if y is None or (x is not None and x[0]<y[0]):missing+=1;na+=1;x=next(xs,None)
            elif x is None or y[0]<x[0]:added+=1;nb+=1;y=next(ys,None)
            else:
                matched+=1;na+=1;nb+=1;changed+=int(x!=y);x=next(xs,None);y=next(ys,None)
    if any((p.stat().st_size,p.stat().st_mtime_ns)!=v for p,v in zip((a,b),initial)):raise ValueError('file changed during run')
    return {'status':'FAIL' if missing or added or changed else 'PASS','source_rows':na,'candidate_rows':nb,'matched_rows':matched,'missing_rows':missing,'added_rows':added,'changed_rows':changed,'source_sha256':hashes[0],'candidate_sha256':hashes[1],'time_seconds':round(time.perf_counter()-start,4),'peak_rss_mib':round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,3),'scope':'exact fixed-width sorted key prototype; process peak RSS excludes kernel cache and tmpfs backing'}
if __name__=='__main__':
    csv.field_size_limit(131072)
    try: r=compare(Path(sys.argv[1]),Path(sys.argv[2])); print(json.dumps(r));raise SystemExit(1 if r['status']=='FAIL' else 0)
    except (ValueError,UnicodeError,csv.Error,OSError) as e:print(json.dumps({'status':'INVALID','reason':str(e)}));raise SystemExit(2)
