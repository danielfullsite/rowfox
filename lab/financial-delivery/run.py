import copy, hashlib, json, random, subprocess, sys, tempfile
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
workspace=tempfile.TemporaryDirectory(prefix='rowfox-financial-benchmark-')
DIR=Path(workspace.name)
raw=json.loads((HERE/'fixture.json').read_text())
days,channels=raw['days'],raw['channels']
def dump(p,v): p.write_text(json.dumps(v,ensure_ascii=False,allow_nan=False,indent=2)+'\n',encoding='utf8')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
ds,cs=DIR/'expected_days.json',DIR/'expected_channels.json'
dump(ds,days);dump(cs,channels)
contract={'version':1,'checks':[{'id':'days','kind':'compare','source':ds.name,'source_sha256':digest(ds),'candidate':'candidate_days.json','key':['date','channel']},{'id':'channels','kind':'compare','source':cs.name,'source_sha256':digest(cs),'candidate':'candidate_channels.json','key':'channel'}]}
cp=DIR/'contract.json';dump(cp,contract);pin=digest(cp)
def clone():return copy.deepcopy(days),copy.deepcopy(channels)
def fix(d,c):pass
def reverse(d,c):d.reverse();c.reverse()
def shuffle(d,c):r=random.Random(2845);r.shuffle(d);r.shuffle(c)
def field_order(d,c):
 for x in (d,c):
  x[:]=[dict(reversed(list(row.items()))) for row in x]
def textnum(d,c):
 for r in d:r['pos_cents']=str(r['pos_cents'])
def textall(d,c):
 for r in c:r['days']=str(r['days'])
def swap(d,c):d[0]['pos_cents'],d[1]['pos_cents']=d[1]['pos_cents'],d[0]['pos_cents']
def offset(d,c):d[0]['reported_cents']+=1;d[1]['reported_cents']-=1
def moved(d,c):d[0]['fee_cents']+=100;d[12]['fee_cents']-=100
def compensated_net(d,c):d[0]['net_cents']+=500;d[12]['net_cents']-=500
def missing_cover(d,c):next(x for x in d if x['reported_cents'] is None)['reported_cents']=0
def null_com(d,c):d[0]['fee_cents']=None
def null_empty(d,c):next(x for x in d if x['reported_cents'] is None)['reported_cents']=''
def cancellation(d,c):d[0]['adjustment_cents']=100;d[1]['adjustment_cents']=-100
def penalty(d,c):next(x for x in d if x['penalty_cents']<0)['penalty_cents']*= -1
def swap_labels(d,c):d[0]['date'],d[1]['date']=d[1]['date'],d[0]['date']
def swap_channel(d,c):d[0]['channel'],d[12]['channel']=d[12]['channel'],d[0]['channel']
def delete(d,c):d.pop(0)
def extra(d,c):x=copy.deepcopy(d[0]);x['date']='2026-01-31';d.append(x)
def dup(d,c):d.append(copy.deepcopy(d[0]))
def replace_duplicate(d,c):d[1]=copy.deepcopy(d[0])
def dropcol(d,c):
 for x in d:x.pop('net_cents')
def extra_col(d,c):
 for x in d:x['unexpected']=''
def stale_summary(d,c):c[0]['shortfall_cents']=0
def late(d,c):c[0]['late_count']=0
def late_amount(d,c):c[0]['late_cents']-=1
def deposit(d,c):c[0]['deposited_cents']+=1;c[1]['deposited_cents']-=1
def commission_pct(d,c):c[0]['fee_percent']=round(c[0]['fee_percent'],2)
def group_count(d,c):c[0]['days']-=1;c[1]['days']+=1
def omit_channel(d,c):c.pop()
def dup_channel(d,c):c.append(copy.deepcopy(c[0]))
def sign(d,c):c[0]['deposit_difference_cents']*= -1
def wrong_day_diff(d,c):d[0]['difference_cents']+=1;d[1]['difference_cents']-=1
def coherent_wrong(d,c):
 d[0]['pos_cents']+=100;d[1]['pos_cents']-=100
 d[0]['difference_cents']+=100;d[1]['difference_cents']-=100
# Predeclared expectations; no discovery-driven relabeling.
cases=[('unchanged',fix,'PASS'),('reordered',reverse,'PASS'),('shuffle',shuffle,'PASS'),('column_order',field_order,'PASS'),('text_amount_same',textnum,'PASS'),('text_count_same',textall,'PASS'),
('swapped_amount',swap,'FAIL'),('offsetting_reported',offset,'FAIL'),('moved_commission',moved,'FAIL'),('offsetting_net',compensated_net,'FAIL'),('unknown_as_zero',missing_cover,'FAIL'),('known_as_null',null_com,'FAIL'),('unknown_as_empty',null_empty,'FAIL'),('cancelled_adjustments',cancellation,'FAIL'),('penalty_wrong_sign',penalty,'FAIL'),('swapped_dates',swap_labels,'FAIL'),('swapped_channels',swap_channel,'FAIL'),('missing_daily_row',delete,'FAIL'),('extra_daily_row',extra,'FAIL'),('duplicate_key',dup,'INVALID'),('duplicate_key_equal_count',replace_duplicate,'INVALID'),('missing_column',dropcol,'FAIL'),('unexpected_column',extra_col,'FAIL'),('stale_shortfall_summary',stale_summary,'FAIL'),('late_count_hidden',late,'FAIL'),('late_amount_cent',late_amount,'FAIL'),('offsetting_deposits',deposit,'FAIL'),('commission_rounding',commission_pct,'FAIL'),('offsetting_group_counts',group_count,'FAIL'),('missing_channel',omit_channel,'FAIL'),('duplicate_channel',dup_channel,'INVALID'),('deposit_difference_sign',sign,'FAIL'),('offsetting_daily_difference',wrong_day_diff,'FAIL'),('coherent_wrong_values',coherent_wrong,'FAIL')]
def totals(d,c):
 # A deliberately weak baseline: count plus sum of gross/net POS and reports,
 # not a claim about a competitor's complete capability; ignores null coverage.
 try:
  value=lambda items,k:sum(int(row[k] or 0) for row in items)
  return 'PASS' if len(d)==len(days) and len(c)==len(channels) and all(value(d,k)==value(days,k) for k in ('pos_cents','reported_cents','net_cents')) else 'FAIL'
 except (ValueError,KeyError,TypeError): return 'FAIL'
def strict_pandas(old,new,keys):
 # Canonical semantics of this benchmark: all flat scalars literal except int/string textual equivalence.
 # Preserve null vs empty and all fields, avoid pandas' default coerce.
 norm=lambda v:None if v is None else str(v)
 if not old or not new:return 'INVALID'
 if any(set(x)!=set(new[0]) for x in new):return 'INVALID'
 a=pd.DataFrame([{k:norm(v) for k,v in x.items()} for x in old],dtype=object)
 b=pd.DataFrame([{k:norm(v) for k,v in x.items()} for x in new],dtype=object)
 if any(k not in b.columns for k in keys):return 'INVALID'
 if b.duplicated(keys).any() or a.duplicated(keys).any():return 'INVALID'
 if set(a.columns)!=set(b.columns):return 'FAIL'
 cols=sorted(a.columns)
 a=a[cols].sort_values(keys).reset_index(drop=True)
 b=b[cols].sort_values(keys).reset_index(drop=True)
 return 'PASS' if a.equals(b) else 'FAIL'
def combined(a,b):return 'INVALID' if 'INVALID' in (a,b) else 'FAIL' if 'FAIL' in (a,b) else 'PASS'
results=[]
for name,mut,expected in cases:
 d,c=clone();mut(d,c)
 dump(DIR/'candidate_days.json',d);dump(DIR/'candidate_channels.json',c)
 r=subprocess.run([sys.executable,'-m','rowfox','check',str(cp),'--contract-sha256',pin,'--json'],cwd=ROOT,capture_output=True,text=True)
 status={0:'PASS',1:'FAIL',2:'INVALID'}.get(r.returncode,'ERROR')
 results.append({'case':name,'expected':expected,'rowfox':status,'aggregate_only':totals(d,c),'pandas_strict':combined(strict_pandas(days,d,['date','channel']),strict_pandas(channels,c,['channel'])),'exit_code':r.returncode})
 if status!=expected:print(name,status,expected,r.stderr,r.stdout[:500],file=sys.stderr)
# Additional approval pin controls, separate from comparison baselines.
d,c=clone();dump(DIR/'candidate_days.json',d);dump(DIR/'candidate_channels.json',c)
def extra_test(name,mutation,restore):
 mutation()
 r=subprocess.run([sys.executable,'-m','rowfox','check',str(cp),'--contract-sha256',pin,'--json'],cwd=ROOT,capture_output=True,text=True)
 restore()
 results.append({'case':name,'expected':'INVALID','rowfox':{0:'PASS',1:'FAIL',2:'INVALID'}.get(r.returncode,'ERROR'),'aggregate_only':None,'pandas_strict':None,'exit_code':r.returncode})
extra_test('source_bytes_changed',lambda:ds.write_bytes(ds.read_bytes()+b' '),lambda:dump(ds,days))
extra_test('contract_pin_changed',lambda:cp.write_bytes(cp.read_bytes()+b' '),lambda:dump(cp,contract))
extra_test('missing_delivery',lambda:(DIR/'candidate_channels.json').unlink(),lambda:dump(DIR/'candidate_channels.json',channels))
summary={'scope':'Synthetic financial delivery verification using a frozen reference generated by an independent existing reconciliation implementation. No production data or external users; portable source CLI, no performance claim. Pandas configured exact; aggregate-only deliberately weak, not a competitor product.','pandas_version':pd.__version__,'days':len(days),'channels':len(channels),'cases':len(results),'rowfox_correct':sum(x['rowfox']==x['expected'] for x in results),'expected_by_status':{s:sum(x['expected']==s for x in results) for s in ('PASS','FAIL','INVALID')},'comparative_cases':len(cases),'pandas_correct':sum(x['pandas_strict']==x['expected'] for x in results if x['pandas_strict'] is not None),'aggregate_only_unsafe_passes':sum(x['aggregate_only']=='PASS' and x['expected']!='PASS' for x in results),'rowfox_unsafe_passes':sum(x['rowfox']=='PASS' and x['expected']!='PASS' for x in results),'results':results}
print(json.dumps(summary,indent=2,ensure_ascii=False,allow_nan=False))
workspace.cleanup()
if summary['rowfox_correct']!=len(results) or summary['pandas_correct']!=len(cases):
 sys.exit(1)
