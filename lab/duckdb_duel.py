"""Independent same-policy native DuckDB comparison. Local public/synthetic files only."""
import csv,hashlib,json,statistics,time,tempfile,sys,resource,random,platform,os
from pathlib import Path
import duckdb
from lab.competitive import suite
from lab.real_world import SOURCE,KEY,NUM
from rowfox.gate import gate
from rowfox.core import InvalidInput
from rowfox import __version__
class PolicyInvalid(Exception):pass
def qi(s):return '"'+s.replace('"','""')+'"'
def qs(s):return "'"+s.replace("'","''")+"'"
def header(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        h=next(csv.reader(f,strict=True),[])
    if not h or len(h)!=len(set(h)) or any(not x.strip() for x in h):raise PolicyInvalid('header')
    return h
def normalized(v):
    # Canonical exact plain-decimal string; no loss of precision.
    integer=f"ltrim(split_part(ltrim({v},'+-'),'.',1),'0')"
    fraction=f"rtrim(split_part({v},'.',2),'0')"
    valid=f"regexp_full_match({v},'[+-]?[0-9]{{1,60}}(\\.[0-9]{{1,30}})?')"
    return f"CASE WHEN NOT {valid} THEN NULL WHEN {integer}='' AND {fraction}='' THEN '0' ELSE (CASE WHEN starts_with({v},'-') THEN '-' ELSE '' END)||coalesce(nullif({integer},''),'0')||(CASE WHEN {fraction}='' THEN '' ELSE '.'||{fraction} END) END"
def db_gate(a,b,key,numeric,mode='full'):
    try:
        ha,hb=header(a),header(b);common=[x for x in ha if x!=key and x in hb]
        if not common or any(x not in ha or x not in hb for x in [key,*numeric]):raise PolicyInvalid('required')
        with duckdb.connect(':memory:') as cx:
            cx.execute('SET threads='+str(int(os.getenv('DUCKDB_THREADS','1'))))
            for label,p,h in [('a',a,ha),('b',b,hb)]:
                schema='{'+','.join(qs(c)+":'VARCHAR'" for c in h)+'}';force='['+','.join(qs(c) for c in h)+']'
                fields=[]
                for c in h:
                    v=qi(c)
                    if c in numeric:
                        if mode=='range':
                            v=f"CASE WHEN regexp_full_match({v},'[+-]?[0-9]{{1,26}}(\\.[0-9]{{1,12}})?') THEN try_cast({v} AS DECIMAL(38,12)) ELSE NULL END"
                        else:v=normalized(v)
                    fields.append(v+' AS '+qi(c))
                q=f"CREATE TEMP TABLE {label} AS SELECT {','.join(fields)} FROM read_csv(?,auto_detect=false,columns={schema},header=true,delim=',',quote='\"',escape='\"',strict_mode=true,nullstr='',force_not_null={force},ignore_errors=false)"
                cx.execute(q,[str(p)])
                k=qi(key);n,unique,bad=cx.execute(f"SELECT count(*),count(DISTINCT {k}),count(*) FILTER (WHERE trim({k})='' OR {k} IS NULL"+''.join(f" OR {qi(c)} IS NULL" for c in numeric)+f") FROM {label}").fetchone()
                if n==0 or n!=unique or bad:raise PolicyInvalid('invalid key or decimal')
            qa=' OR '.join(f'a.{qi(c)} IS DISTINCT FROM b.{qi(c)}' for c in common)
            k=qi(key)
            # FULL OUTER JOIN; count exact changed, missing, added and matched.
            n,m,matched,changed=cx.execute(f"SELECT count(a.{k}),count(b.{k}),count(*) FILTER (WHERE a.{k} IS NOT NULL AND b.{k} IS NOT NULL),count(*) FILTER (WHERE a.{k} IS NOT NULL AND b.{k} IS NOT NULL AND ({qa})) FROM a FULL OUTER JOIN b ON a.{k}=b.{k}").fetchone()
        return {'status':'PASS' if n==m==matched and not changed and set(ha)==set(hb) else 'FAIL','matched_rows':matched,'changed_rows':changed,'source_rows':n,'candidate_rows':m,'missing_rows':n-matched,'added_rows':m-matched,'columns_changed':set(ha)!=set(hb),'source_sha256':file_hash(a),'candidate_sha256':file_hash(b)}
    except (PolicyInvalid,duckdb.Error,csv.Error,UnicodeError,OSError):
        return {'status':'INVALID'}
def file_hash(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def fox(a,b,key,num):
    try:return gate(a,b,key,num)
    except InvalidInput:return {'status':'INVALID'}
def accuracy():
    out=[]
    for name,want,a,b,k,num in suite():
        f=fox(a,b,k,num);d=db_gate(a,b,k,num)
        out.append({'case':name,'expected':want,'rowfox':f['status'],'duckdb':d['status']})
    return out
def fixtures(folder,n,profile):
    with SOURCE.open() as f: header=next(f);rows=f.readlines()
    a,b=folder/'a.csv',folder/'b.csv'
    def line(i,change=False):
        original=f'{i:08d}-'+rows[i%len(rows)]
        if change and i==n//2:
            parts=original.split(',');parts[1]='999.0';original=','.join(parts)
        if profile=='quoted':
            # quoted nonnumeric category valid Unicode; both sides contain exact same field
            parts=original.rstrip('\n').split(',');parts[-1]='"'+parts[-1]+'–é"';original=','.join(parts)+'\n'
        return original
    order=range(n) if profile!='shuffled' else range(n-1,-1,-1)
    if profile=='random':
        order=list(range(n));random.Random(721).shuffle(order)
    with a.open('w') as f:
        f.write(header)
        for i in range(n):f.write(line(i))
    with b.open('w') as f:
        f.write(header)
        for i in order:f.write(line(i,True))
    return a,b
def bench(n,profile,runs=3):
    with tempfile.TemporaryDirectory() as td:
        a,b=fixtures(Path(td),n,profile);methods={'rowfox':lambda:fox(a,b,KEY,NUM),'duckdb_range':lambda:db_gate(a,b,KEY,NUM,'range')}
        expected={'status':'FAIL','matched_rows':n,'source_rows':n,'candidate_rows':n,'changed_rows':1,'missing_rows':0,'added_rows':0,'columns_changed':False,'source_sha256':file_hash(a),'candidate_sha256':file_hash(b)}
        times={k:[] for k in methods};engines={}
        for run in range(runs+1):
            for k in (list(methods) if run%2==0 else list(reversed(methods))):
                t=time.perf_counter();r=methods[k]();elapsed=(time.perf_counter()-t)*1000
                assert all(r.get(x)==v for x,v in expected.items()),(k,r,expected)
                if run:times[k].append(round(elapsed,3))
                if k=='rowfox':engines[k]=r['engine']
        return {'rows':n,'profile':profile,'duckdb_threads':int(os.getenv('DUCKDB_THREADS','1')),'bytes':[a.stat().st_size,b.stat().st_size],'expected':expected,'engines':engines,'samples_ms':times,'medians_ms':{k:statistics.median(v) for k,v in times.items()},'peak_process_rss_kib_combined':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
if __name__=='__main__':
    if len(sys.argv)==1:
        cases=accuracy();print(json.dumps({'rowfox':__version__,'duckdb':duckdb.__version__,'cases':cases,'summary':{x:sum(c[x]==c['expected'] for c in cases) for x in ('rowfox','duckdb')}},indent=2))
    else:print(json.dumps(bench(int(sys.argv[1]),sys.argv[2],int(sys.argv[3]) if len(sys.argv)>3 else 3)))
