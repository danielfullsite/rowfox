from pathlib import Path
from tempfile import TemporaryDirectory
from rowfox.core import read_table,compare
from andon.spec import Spec
import andon,json
checks=[{'schema.columns':{'source':'b','required':['id','amount'],'forbid_extra':True}},
        {'schema.unique':{'source':'a','column':'id'}},{'schema.unique':{'source':'b','column':'id'}},
        {'schema.not_null':{'source':'a','columns':['id','amount']}},{'schema.not_null':{'source':'b','columns':['id','amount']}},
        {'reconcile.row_count':{'left':{'source':'a'},'right':{'source':'b'},'tolerance':0}},
        {'reconcile.keys':{'column':'id','left':{'source':'a'},'right':{'source':'b'},'mode':'equal'}},
        {'reconcile.group_sum':{'column':'amount','by':'id','left':{'source':'a'},'right':{'source':'b'},'tolerance':0}},
        {'reconcile.sum':{'column':'amount','left':{'source':'a'},'right':{'source':'b'},'tolerance':0}}]
cases=[('small_control','K1','100','K1','100','PASS'),
 ('small_delta','K1','100','K1','101','FAIL'),
 ('binary64_boundary_control','K1','9007199254740992','K1','9007199254740992','PASS'),
 ('binary64_boundary_delta','K1','9007199254740992','K1','9007199254740993','FAIL'),
 ('long_decimal_control','K1','100000000.000000001','K1','100000000.000000001','PASS'),
 ('long_decimal_delta','K1','100000000.000000001','K1','100000000.000000002','FAIL'),
 ('leading_zero_id_control','001','100','001','100','PASS'),
 ('leading_zero_id_changed','001','100','1','100','FAIL')]
out=[]
with TemporaryDirectory(dir=Path.cwd()) as t:
 p=Path(t)
 for name, a_id,a_val,b_id,b_val,expect in cases:
  (p/'a.csv').write_text(f'id,amount\n{a_id},{a_val}\n')
  (p/'b.csv').write_text(f'id,amount\n{b_id},{b_val}\n')
  f=compare(read_table(p/'a.csv'),read_table(p/'b.csv'),'id',['amount'])
  o=andon.run(Spec.from_dict({'version':1,'sources':{'a':'a.csv','b':'b.csv'},'checks':checks},p))
  out.append({'case':name,'expected':expect,'source':{'id':a_id,'amount':a_val},'candidate':{'id':b_id,'amount':b_val},'rowfox':f['status'],'andon':o.verdict,'andon_code':o.exit_code(),'andon_evidence':[x.to_dict() for x in o.results if x.kind in ['reconcile.keys','reconcile.group_sum','reconcile.sum']]})
for x in out: print(x['case'],x['expected'],x['rowfox'],x['andon'],x['andon_code'])
Path('edge-results.json').write_text(json.dumps({'cases':out,'declared_scope':'strict keyed literal IDs and exact zero-tolerance numerical reconciliation; no model calls; synthetic edge cases, not production error rates','checks':checks},indent=2)+'\n')
