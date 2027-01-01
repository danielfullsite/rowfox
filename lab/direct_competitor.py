"""Compare the exact pinned external csv-reconcile implementation.
Review the upstream file before executing; no download, network, or model calls.
Benchmarks use only public/synthetic fixtures. Run each timing in a fresh process.
"""
import csv, json, sys, importlib.util, hashlib, os, time, statistics, resource, platform
from decimal import localcontext, Context, Inexact
from pathlib import Path
from lab.competitive import suite, generate_scale
from lab.real_world import KEY, NUM
from rowfox.core import compare, read_table, InvalidInput
from rowfox import __version__
import tempfile
if len(sys.argv) not in (2,4):
    raise SystemExit("usage: python -m lab.direct_competitor /path/to/reconcile.py [rowfox|csv_reconcile repeated|unique]")
p=Path(sys.argv[1]).resolve(); b=p.read_bytes()
sha=hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
assert sha=="474a09fcdbd6a20c7442085a81f2d2395ed1ca99"
from decimal import getcontext
original=getcontext().copy()
spec=importlib.util.spec_from_file_location("external_reconcile",p); mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
getcontext().prec=original.prec;getcontext().traps[Inexact]=original.traps[Inexact]
def raw(a,b,key,numeric):
    with localcontext() as ctx:
        ctx.prec=100;ctx.traps[Inexact]=True
        try:
            r=mod.reconcile(a,b,[key],numeric)
            if r['blank_records'][0] or r['blank_records'][1] or r['duplicates']:return 'INVALID'
            return 'PASS' if r['match'] else 'FAIL'
        except (ValueError,ArithmeticError,csv.Error,OSError) as e:return 'INVALID'
def fox(a,b,key,numeric):
    try:return compare(read_table(a),read_table(b),key,numeric)['status']
    except InvalidInput:return 'INVALID'
def summary(cases):
    return {name:{'exact_status':sum(c[name]==c['expected'] for c in cases),'accept_block':sum((c[name]=='PASS')==(c['expected']=='PASS') for c in cases),'unsafe_passes':sum(c[name]=='PASS' and c['expected']!='PASS' for c in cases),'false_alarms':sum(c[name]!='PASS' and c['expected']=='PASS' for c in cases)} for name in ['rowfox','csv_reconcile']}
if len(sys.argv)==4:
    n=45000; tool,profile=sys.argv[2:4]
    if tool not in ('rowfox','csv_reconcile') or profile not in ('repeated','unique'):
        raise SystemExit("invalid tool/profile")
    fn=fox if tool=='rowfox' else raw
    with tempfile.TemporaryDirectory() as td:
        a,b=generate_scale(Path(td),n,profile)
        assert fn(a,b,KEY,NUM)=='FAIL'
        samples=[]
        for _ in range(5):
            t=time.perf_counter(); assert fn(a,b,KEY,NUM)=='FAIL'; samples.append(round((time.perf_counter()-t)*1000,3))
        print(json.dumps({'tool':tool,'profile':profile,'rows':n,'median_ms':statistics.median(samples),'samples_ms':samples,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}))
else:
    cases=[{'case':name,'expected':exp,'rowfox':fox(a,b,k,num),'csv_reconcile':raw(a,b,k,num)} for name,exp,a,b,k,num in suite()]
    print(json.dumps({'rowfox_version':__version__,'csv_reconcile_blob':sha,'python':platform.python_version(),'scope':'Same 32 cases from lab.competitive. Native report match reflects acceptance, duplicate/blank flags mapped INVALID; errors mapped INVALID. Different supported decimal syntax and schema semantics are policy differences, not upstream defects.','summary':summary(cases),'cases':cases},indent=2))
