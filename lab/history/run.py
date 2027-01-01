"""Count changes across authentic upstream snapshots, comparing cells as text."""
import csv, hashlib, json, os, platform, statistics, time, urllib.request
from importlib.metadata import version
from pathlib import Path
os.environ['POLARS_MAX_THREADS']='4'
import duckdb
import pandas as pd
import polars as pl
from datacompy import PolarsCompare
import csv_diff
from rowfox.gate import gate
import rowfox

base=Path(__file__).resolve().parent
manifest=json.loads((base/'files.json').read_text())
db=duckdb.connect(config={'threads':4})

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def reference(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.reader(f,strict=True)
        header=next(reader)
        result={}
        for row in reader:
            if len(row)!=len(header) or not row[0].strip() or row[0] in result:
                raise ValueError(p)
            result[row[0]]=row[1:]
        return header,result

def pandas(a,b,k):
    x,y=[pd.read_csv(p,dtype=str,na_filter=False,index_col=k) for p in (a,b)]
    keys=x.index.intersection(y.index)
    return len(x)-len(keys),len(y)-len(keys),int((x.loc[keys]!=y.loc[keys]).any(axis=1).sum())

def frames(a,b):
    return [pl.read_csv(p,infer_schema=False).fill_null('') for p in (a,b)]

def polars(a,b,k):
    x,y=frames(a,b)
    common=x.join(y,on=k)
    changes=pl.any_horizontal([pl.col(c)!=pl.col(c+'_right') for c in x.columns if c!=k])
    return x.height-common.height,y.height-common.height,common.select(changes.sum()).item()

def datacompy(a,b,k):
    x,y=frames(a,b)
    c=PolarsCompare(x,y,join_columns=k,abs_tol=0,rel_tol=0,cast_column_names_lower=False)
    return c.df1_unq_rows.height,c.df2_unq_rows.height,c.intersect_rows.height-c.count_matching_rows()

def duck(a,b,k):
    with a.open(newline='',encoding='utf-8-sig') as f:
        columns=next(csv.reader(f))
    def ident(c):
        return '"'+c.replace('"','""')+'"'
    src="read_csv(?,all_varchar=true,header=true,delim=',',quote='\"',escape='\"',nullstr='')"
    diff=' OR '.join('x.'+ident(c)+' IS DISTINCT FROM y.'+ident(c) for c in columns[1:])
    key=ident(k)
    query=f"""SELECT count(*) FILTER (y.{key} IS NULL),count(*) FILTER (x.{key} IS NULL),
        count(*) FILTER (x.{key} IS NOT NULL AND y.{key} IS NOT NULL AND ({diff}))
        FROM {src} x FULL JOIN {src} y ON x.{key}=y.{key}"""
    return db.execute(query,[str(a),str(b)]).fetchone()

def csvdiff(a,b,k):
    with a.open(newline='',encoding='utf-8-sig') as left,b.open(newline='',encoding='utf-8-sig') as right:
        d=csv_diff.compare(csv_diff.load_csv(left,key=k,dialect='excel'),csv_diff.load_csv(right,key=k,dialect='excel'))
    return len(d['removed']),len(d['added']),len(d['changed'])

def run():
    out=dict(platform=platform.platform(),python=platform.python_version(),
        versions={m:version(m) for m in ['duckdb','polars','datacompy','csv-diff','pandas']},pairs={})
    out['versions']['rowfox']=rowfox.__version__
    out['scanner_sha256']=digest(Path(rowfox.__file__).with_name('_scan.cpp')) if Path(rowfox.__file__).with_name('_scan.cpp').exists() else None
    for filename,item in manifest.items():
        p=Path(filename)
        if not p.exists():
            p.write_bytes(urllib.request.urlopen(item['url'],timeout=90).read())
        if digest(p)!=item['sha256']:
            raise ValueError(filename)
    for n in sorted({name[:-5] for name in manifest}):
        a,b=[Path(n+i+'.csv') for i in '10']
        head,x=reference(a)
        other,y=reference(b)
        if head!=other:raise ValueError(n)
        k=head[0]
        expected=(len(x.keys()-y.keys()),len(y.keys()-x.keys()),sum(x[i]!=y[i] for i in x.keys()&y.keys()))
        record=out['pairs'][n]=dict(key=k,rows=[len(x),len(y)],removed_added_changed=expected,ms={})
        del x,y
        methods=[gate,polars,duck,pandas,datacompy,csvdiff]
        for i in range(7):
            for fn in methods[i:]+methods[:i]:
                start=time.perf_counter_ns()
                r=fn(a,b,k)
                if fn==gate:
                    actual=r['missing_rows'],r['added_rows'],r['changed_rows']
                    record['engine']=r['engine']
                    hashes=r['source_sha256'],r['candidate_sha256']
                else:
                    actual=r
                    hashes=digest(a),digest(b)
                ms=(time.perf_counter_ns()-start)/1e6
                if hashes!=(manifest[a.name]['sha256'],manifest[b.name]['sha256']) or actual!=expected:
                    raise AssertionError((n,fn.__name__,actual,expected))
                if i:record['ms'].setdefault(fn.__name__,[]).append(round(ms,4))
        record['median_ms']={m:round(statistics.median(ts),3) for m,ts in record['ms'].items()}
        print(n,expected,record['engine'],record['median_ms'],flush=True)
        Path('results.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':
    run()
