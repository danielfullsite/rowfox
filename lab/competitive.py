"""Public-data acceptance benchmark. Actual tool implementations; no inferred wins.

Raw comparator modes are explicitly not strict policy validators. The strong
adapters enforce the same key/schema/decimal policy before comparing.
No personal data, network, or model calls.
"""
from __future__ import annotations
import argparse,csv,hashlib,importlib.metadata as md,json,platform,re,tempfile,time,statistics,sys
from decimal import Decimal
from pathlib import Path
from lab.real_world import SOURCE,NUM,KEY,CASES,generate,write
from rowfox import __version__
from rowfox.core import compare,read_table,InvalidInput

class PolicyInvalid(ValueError): pass

DEC=re.compile(r"[+-]?[0-9]{1,60}(?:\.[0-9]{1,30})?\Z")
def norm(s):
    if not isinstance(s,str) or not DEC.fullmatch(s):raise PolicyInvalid("invalid decimal")
    d=Decimal(s)
    value=format(d,'f')
    if '.' in value:value=value.rstrip('0').rstrip('.')
    return '0' if d==0 else value

def strict_rows(path,key,numeric):
    """Independent stdlib policy, not Rowfox's parser."""
    with Path(path).open(newline='',encoding='utf-8-sig') as f:
        r=csv.reader(f,strict=True);h=next(r)
        if not h or any(not k.strip() for k in h) or len(h)!=len(set(h)) or key not in h or any(c not in h for c in numeric):raise PolicyInvalid('bad header')
        i=h.index(key);num=[h.index(c) for c in numeric];ids=set();rows=[]
        for line in r:
            if len(line)!=len(h) or not line[i] or line[i] in ids:raise PolicyInvalid('bad row/key')
            ids.add(line[i])
            for n in num:line[n]=norm(line[n])
            rows.append(line)
    if not rows:raise PolicyInvalid('empty')
    return h,rows

def rowfox(a,b,key,numeric):
    return compare(read_table(a),read_table(b),key,numeric)['status']

def pandas_exact(a,b,key,numeric):
    import pandas as pd
    def load(p):
        h,r=strict_rows(p,key,numeric)
        return pd.DataFrame(r,columns=h,dtype='object').set_index(key).sort_index().sort_index(axis=1)
    return 'PASS' if load(a).equals(load(b)) else 'FAIL'

def datacompy_raw(a,b,key,numeric):
    import pandas as pd
    from datacompy import PandasCompare
    left=pd.read_csv(a);right=pd.read_csv(b)
    c=PandasCompare(left,right,join_columns=key,abs_tol=0,rel_tol=0,cast_column_names_lower=False)
    return 'PASS' if c.matches() else 'FAIL'

def datacompy_strict(a,b,key,numeric):
    import pandas as pd
    from datacompy import PandasCompare
    h,x=strict_rows(a,key,numeric);j,y=strict_rows(b,key,numeric)
    if set(h)!=set(j):return 'FAIL'
    c=PandasCompare(pd.DataFrame(x,columns=h,dtype='object'),pd.DataFrame(y,columns=j,dtype='object'),join_columns=key,abs_tol=0,rel_tol=0,cast_column_names_lower=False)
    return 'PASS' if c.matches() else 'FAIL'

def _daff_diff(a,b,key):
    import daff
    f=daff.CompareFlags();f.ordered=False;f.addPrimaryKey(key)
    d=daff.TableDiff(daff.compareTables(daff.PythonTableView(a),daff.PythonTableView(b),f).align(),f)
    d.hilite(daff.PythonTableView([]))
    return 'FAIL' if d.hasDifference() or d.hasSchemaDifference() else 'PASS'

def daff_raw(a,b,key,numeric):
    def load(p):
        with open(p,newline='',encoding='utf8') as f:return list(csv.reader(f))
    return _daff_diff(load(a),load(b),key)

def daff_strict(a,b,key,numeric):
    h,x=strict_rows(a,key,numeric);j,y=strict_rows(b,key,numeric)
    if set(h)!=set(j):return 'FAIL'
    # Explicit schema ordering per policy; do not treat column order as corruption.
    idx=[j.index(c) for c in h];y=[[row[i] for i in idx] for row in y]
    return _daff_diff([h,*x],[h,*y],key)

def duckdb_strict(a,b,key,numeric):
    import duckdb,pandas as pd
    h,x=strict_rows(a,key,numeric);j,y=strict_rows(b,key,numeric)
    if set(h)!=set(j):return 'FAIL'
    left=pd.DataFrame(x,columns=h,dtype='object');right=pd.DataFrame(y,columns=j,dtype='object')[h]
    with duckdb.connect(':memory:') as cx:
        # One thread for reproducibility. Strings retain all decimal precision.
        cx.execute('SET threads=1')
        cx.register('lhs',left);cx.register('rhs',right)
        n=cx.execute('SELECT count(*) FROM ((SELECT * FROM lhs EXCEPT ALL SELECT * FROM rhs) UNION ALL (SELECT * FROM rhs EXCEPT ALL SELECT * FROM lhs))').fetchone()[0]
    return 'FAIL' if n else 'PASS'

def csvdiff_raw(a,b,key,numeric):
    from csv_diff import load_csv,compare as diff
    with open(a,newline='',encoding='utf8') as x,open(b,newline='',encoding='utf8') as y:
        r=diff(load_csv(x,key=key,dialect='excel'),load_csv(y,key=key,dialect='excel'))
    return 'FAIL' if any(r.values()) else 'PASS'

TOOLS={'rowfox':rowfox,'pandas_exact':pandas_exact,'datacompy_raw':datacompy_raw,'datacompy_strict':datacompy_strict,
       'daff_raw':daff_raw,'daff_strict':daff_strict,'duckdb_strict':duckdb_strict,'csvdiff_raw':csvdiff_raw}
def safe(fn,*args):
    try:return fn(*args),None
    except (KeyboardInterrupt,SystemExit):raise
    except (InvalidInput,PolicyInvalid) as e:return 'INVALID',type(e).__name__
    except Exception as e:return 'ERROR',type(e).__name__

def precision_cases(root):
    fields=['id','amount','region','code']
    rows=[{'id':'001','amount':'9007199254740993','region':'NA','code':'NULL'},{'id':'002','amount':'123456789.123','region':'EU','code':'001'},
          {'id':'003','amount':'0.000000000000000000000000000001','region':'nan','code':'N/A'},
          {'id':'004','amount':'0','region':'','code':'000'},{'id':'005','amount':'-12.50','region':'APAC','code':'None'}]
    source=root/'precision.csv';write(source,rows,fields)
    mutations={
      'identity':'PASS','reverse':'PASS','equivalent_decimal':'PASS','add_zero':'PASS',
      'high_precision_integer':'FAIL','fractional_precision':'FAIL','literal_na_to_blank':'FAIL',
      'code_leading_zero':'FAIL','key_leading_zero':'FAIL','missing_row':'FAIL','unapproved_addition':'FAIL',
      'duplicate_key':'INVALID','invalid_exponent':'INVALID','blank_key':'INVALID'}
    for name,expected in mutations.items():
        import copy
        candidate=copy.deepcopy(rows)
        if name=='reverse':candidate.reverse()
        elif name=='equivalent_decimal':candidate[1]['amount']='123456789.12300'
        elif name=='add_zero':candidate[3]['amount']='-0.000'
        elif name=='high_precision_integer':candidate[0]['amount']='9007199254740992'
        elif name=='fractional_precision':candidate[2]['amount']='0'
        elif name=='literal_na_to_blank':candidate[0]['region']=''
        elif name=='code_leading_zero':candidate[1]['code']='1'
        elif name=='key_leading_zero':candidate[0]['id']='1'
        elif name=='missing_row':candidate.pop()
        elif name=='unapproved_addition':
            extra=candidate[0].copy();extra['id']='006';candidate.append(extra)
        elif name=='duplicate_key':candidate.append(candidate[0].copy())
        elif name=='invalid_exponent':candidate[1]['amount']='1e-2'
        elif name=='blank_key':candidate[0]['id']=''
        path=root/f'{name}.csv';write(path,candidate,fields)
        yield name,expected,source,path,'id',['amount']

def suite():
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        with SOURCE.open(newline='',encoding='utf8') as f:
            data=csv.DictReader(f);rows=list(data);fields=data.fieldnames
        for name,expected in CASES.items():
            p=root/f'weather-{name}.csv';generate(p,rows,fields,name)
            yield 'NOAA-'+name,expected,SOURCE,p,KEY,NUM
        for name,expected,a,b,key,numeric in precision_cases(root):yield 'PRECISION-'+name,expected,a,b,key,numeric

def accuracy():
    cases=[]
    for label,expected,a,b,key,numeric in suite():
        r={'case':label,'expected':expected,'outcomes':{},'errors':{}}
        for name,fn in TOOLS.items():
            status,err=safe(fn,a,b,key,numeric)
            r['outcomes'][name]=status
            if err:r['errors'][name]=err
        cases.append(r)
    summary={}
    for t in TOOLS:
        summary[t]={'correct_decisions':sum((c['outcomes'][t]=='PASS')==(c['expected']=='PASS') for c in cases),
                    'exact_status':sum(c['outcomes'][t]==c['expected'] for c in cases),
                    'unsafe_passes':sum(c['outcomes'][t]=='PASS' and c['expected']!='PASS' for c in cases),
                    'false_alarms':sum(c['outcomes'][t]!='PASS' and c['expected']=='PASS' for c in cases),
                    'operational_errors':sum(c['outcomes'][t]=='ERROR' for c in cases)}
    return {'engine':__version__,'dependencies':{x:md.version(x) for x in ['pandas','datacompy','daff','duckdb','csv-diff']},'scope':'18 authored cases on 1461 real NOAA observations, 14 authored high-precision/literal cases. Raw comparison modes are not policy validators. Strong adapters use independent strict parsing and exact numeric canonicalization; no generalized accuracy claims.','summary':summary,'cases':cases}

def generate_scale(root,n,profile="repeated"):
    with SOURCE.open(newline='',encoding='utf8') as f:
        data=csv.DictReader(f);base=list(data);fields=data.fieldnames
    rows=[]
    for i in range(n):
        r=base[i%len(base)].copy();r[KEY]=f'{i:06d}-{r[KEY]}'
        if profile=='unique':
            for j,field in enumerate(NUM):r[field]=f'{i+j*n}.{i%1000000:06d}'
        rows.append(r)
    a=root/'source.csv';b=root/'candidate.csv';write(a,rows,fields)
    changed=[r.copy() for r in rows];changed[n//2]['precipitation']=str(Decimal(changed[n//2]['precipitation'])+1);write(b,changed,fields)
    return a,b

def timing(tool,n,repeats=5,profile="repeated"):
    name=tool;fn=TOOLS[name]
    with tempfile.TemporaryDirectory() as temp:
        a,b=generate_scale(Path(temp),n,profile)
        times=[]
        # One warm-up verifies the expected decision and loads dependencies.
        assert fn(a,b,KEY,NUM)=='FAIL'
        for i in range(repeats):
            start=time.perf_counter();assert fn(a,b,KEY,NUM)=='FAIL';times.append(time.perf_counter()-start)
        import resource
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return {'engine':__version__,'tool':name,'rows':n,'profile':profile,'repeats':repeats,'median_ms':round(statistics.median(times)*1000,3),
            'samples_ms':[round(t*1000,3) for t in times],'peak_process_rss_kib':rss,
            'scope':'Linux process peak RSS includes imports, fixture construction and comparator; timings include parsing and comparison, not process startup. Rowfox returns detailed findings and totals, some baselines boolean only.'}

if __name__=='__main__':
    parser=argparse.ArgumentParser();sub=parser.add_subparsers(dest='cmd',required=True);sub.add_parser('accuracy')
    t=sub.add_parser('time');t.add_argument('--tool',required=True,choices=TOOLS);t.add_argument('--rows',type=int,required=True);t.add_argument('--repeats',type=int,default=5);t.add_argument('--profile',choices=['repeated','unique'],default='repeated')
    args=parser.parse_args()
    print(json.dumps(accuracy() if args.cmd=='accuracy' else timing(args.tool,args.rows,args.repeats,args.profile),indent=2))
