from pathlib import Path
import csv, copy, json, hashlib, tempfile, platform, subprocess
from decimal import Decimal
from collections import defaultdict
import andon, yaml, openpyxl, pandas
from rowfox import __version__ as ROWFOX_VERSION
from rowfox.core import read_table, compare, run_contract, make_receipt, replay_receipt, group_compare, InvalidInput
from lab.real_world import SOURCE, KEY, NUM, CASES, generate, write
from andon.spec import Spec

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def writejson(p,v):p.write_text(json.dumps(v,indent=2)+'\n')
def areport(directory,sources,checks):
    s=Spec.from_dict({'version':1,'sources':sources,'checks':checks},directory)
    r=andon.run(s)
    return {'status':r.verdict,'exit':r.exit_code(),'strict_exit':r.exit_code(strict=True),
            'checks':[{'kind':x.kind,'check':x.name,'status':x.status.value,'summary':x.summary} for x in r.results],
            'not_checked':r.not_checked}
def block(r):return r['status']!='PASS'
def fox(fn):
    try:
        r=fn()
        return {'status':r['status'],'checks':[{ 'id':x['id'],'status':x['result']['status']} for x in r.get('checks',[])]}
    except InvalidInput as e: return {'status':'INVALID','reason':str(e)}
def gate_checks(fields, cats):
    left={'source':'source'};right={'source':'candidate'}
    checks=[{'schema.columns':{'source':'candidate','required':fields,'forbid_extra':True}},
            {'schema.unique':{'source':'source','column':KEY}},
            {'schema.unique':{'source':'candidate','column':KEY}},
            {'schema.not_null':{'source':'source','columns':fields}},
            {'schema.not_null':{'source':'candidate','columns':fields}},
            {'schema.allowed_values':{'source':'candidate','column':'weather','allowed':cats}},
            {'reconcile.row_count':{'left':left,'right':right,'tolerance':0}},
            {'reconcile.keys':{'left':left,'right':right,'column':KEY,'mode':'equal'}}]
    for col in NUM:
        checks.append({'name':f'{col} per-key numeric compare', 'reconcile.group_sum':{'left':left,'right':right,'column':col,'by':KEY,'tolerance':0}})
    for cat in cats:
        filt=f'weather == {cat!r}'
        checks.append({'name':f'{cat} key set', 'reconcile.keys':{'left':{'source':'source','where':filt},'right':{'source':'candidate','where':filt},'column':KEY,'mode':'equal'}})
    return checks
def summary(cases):
    return {k:{'pass_block_correct':sum((c[k]['status']=='PASS')==(c['expected']=='PASS') for c in cases),
               'unsafe_pass':sum(c[k]['status']=='PASS' and c['expected']!='PASS' for c in cases),
               'false_alarm':sum(c[k]['status']!='PASS' and c['expected']=='PASS' for c in cases)}
             for k in ['rowfox','andon']}
with tempfile.TemporaryDirectory(dir=Path.cwd(),prefix='fixtures-') as tmp:
    p=Path(tmp)
    src=p/'source.csv';src.write_bytes(SOURCE.read_bytes())
    with src.open(newline='') as f:
        reader=csv.DictReader(f);rows=list(reader);fields=reader.fieldnames
    cats=sorted({r['weather'] for r in rows})
    checks=gate_checks(fields,cats)
    sources={'source':'source.csv','candidate':'candidate.csv'}
    cases=[]
    for name,expected in CASES.items():
        candidate=p/'candidate.csv'
        generate(candidate,rows,fields,name)
        cases.append({'case':name,'expected':expected,'rowfox':fox(lambda:compare(read_table(src),read_table(candidate),KEY,NUM)),
                       'andon':areport(p,sources,checks)})
    print('TABLE_SHARED',summary(cases),flush=True)
    for c in cases:print(c['case'],c['expected'],c['rowfox']['status'],c['andon']['status'],flush=True)
    # Cross-artifact comparison: numeric report group sum/count, shared CSV output.
    # Andon requires the claimed group file to carry original measure names. Both see the same files.
    groups=defaultdict(lambda:[Decimal(0),0])
    for row in rows:
        g=groups[row['weather']];g[0]+=Decimal(row['precipitation']);g[1]+=1
    grouped=[{'weather':k,'precipitation':str(v[0]),'days':str(v[1])} for k,v in sorted(groups.items())]
    source_group=p/'source-groups.csv';write(source_group,grouped,['weather','precipitation','days'])
    groupfile=p/'summary.csv'
    group_checks=[{'schema.unique':{'source':'summary','column':'weather'}},
                  {'reconcile.group_sum':{'column':'precipitation','by':'weather','left':{'source':'source'},'right':{'source':'summary'},'tolerance':0.000001}},
                  {'reconcile.group_sum':{'column':'days','by':'weather','left':{'source':'source_groups'},'right':{'source':'summary'},'tolerance':0}}]
    dcases=[]
    dsrc={**sources,'summary':'summary.csv','source_groups':'source-groups.csv'}
    for name in ('correct','offsetting_export','offsetting_group','wrong_group_count','missing_export','missing_summary'):
        generate(candidate,rows,fields,'equal_total_transfer' if name=='offsetting_export' else 'identical')
        g=copy.deepcopy(grouped)
        if name=='offsetting_group':
            g[0]['precipitation']=str(Decimal(g[0]['precipitation'])+1);g[1]['precipitation']=str(Decimal(g[1]['precipitation'])-1)
        if name=='wrong_group_count':g[0]['days']=str(int(g[0]['days'])-1)
        write(groupfile,g,['weather','precipitation','days'])
        if name=='missing_export':candidate.unlink()
        if name=='missing_summary':groupfile.unlink()
        c=p/'contract.json'
        writejson(c,{'version':1,'checks':[{'id':'export','kind':'compare','source':'source.csv','source_sha256':sha(src),'candidate':'candidate.csv','key':KEY,'numeric':NUM},
            {'id':'summary','kind':'group','source':'source.csv','source_sha256':sha(src),'candidate':'summary.csv','by':['weather'],'amount':'precipitation','total':'precipitation','count':'days'}]})
        dcases.append({'case':name,'expected':'PASS' if name=='correct' else 'FAIL',
                       'rowfox':fox(lambda:run_contract(c,sha(c))),
                       'andon':areport(p,dsrc,checks+group_checks)})
    print('DELIVERY_SHARED',summary(dcases),flush=True)
    for case in dcases: print(case['case'],case['rowfox']['status'],case['andon']['status'],flush=True)
    # Approved edit: Andon natively lacks edit rules, but exact target is materialized from reviewed source + edit (additional prep).
    expected_rows=copy.deepcopy(rows);expected_rows[1]['precipitation']='9.9'
    expect=p/'approved-target.csv';write(expect,expected_rows,fields)
    edit_contract=p/'edit.json'
    writejson(edit_contract,{'version':1,'checks':[{'id':'edit','kind':'edit','source':'source.csv','source_sha256':sha(src),'candidate':'candidate.csv','key':KEY,'numeric':NUM,'changes':[{'row':'2012-01-02','field':'precipitation','before':'10.9','after':'9.9'}]}]})
    ecases=[]
    for case in ('correct','unchanged','unapproved_cell','missing_row','duplicate_row'):
        r=copy.deepcopy(expected_rows if case!='unchanged' else rows)
        if case=='unapproved_cell':r[2]['precipitation']='1.8'
        if case=='missing_row':r.pop()
        if case=='duplicate_row':r.append(r[-1].copy())
        write(candidate,r,fields)
        ecases.append({'case':case,'expected':'PASS' if case=='correct' else 'FAIL','rowfox':fox(lambda:run_contract(edit_contract,sha(edit_contract))),
                       'andon':areport(p,{'source':'approved-target.csv','candidate':'candidate.csv'},checks)})
    print('EDIT_MATERIALIZED_TARGET',summary(ecases),flush=True)
    # Source-pin / receipt: both files changed together. This is an extra Rowfox policy, NOT an Andon defect.
    generate(candidate,rows,fields,'identical')
    c=p/'pin.json';writejson(c,{'version':1,'checks':[{'id':'export','kind':'compare','source':'source.csv','source_sha256':sha(src),'candidate':'candidate.csv','key':KEY,'numeric':NUM}]})
    pin=sha(c); receipt=p/'receipt.json';writejson(receipt,make_receipt(run_contract(c,pin)))
    replay_before=replay_receipt(c,receipt,pin)['receipt_reproduced']
    altered=copy.deepcopy(rows);altered[1]['precipitation']='9.9'
    write(src,altered,fields);write(candidate,altered,fields)
    pins={'source_and_candidate_changed_consistently':{'rowfox':fox(lambda:run_contract(c,pin)),'andon':areport(p,sources,checks)},
          'receipt_reproduced_before':replay_before,'receipt_after':fox(lambda:replay_receipt(c,receipt,pin))}
    print('PIN', pins['source_and_candidate_changed_consistently']['rowfox']['status'],pins['source_and_candidate_changed_consistently']['andon']['status'],pins['receipt_after']['status'],flush=True)
    # Workbook scan isn't exact file comparison. Same fixtures, different scopes. 
    wsrc=p/'original.xlsx';wcand=p/'candidate.xlsx'
    def workbook(path,mode):
        wb=openpyxl.Workbook();ws=wb.active;ws.title='Summary'
        ws.append(['id','amount'])
        for i in range(1,7):ws.append([f'K{i}', i])
        if mode=='numeric_change':ws['B3']=99
        if mode=='explicit_error':ws['B3']='#REF!'
        if mode=='uncached_formula':ws['B3']='=1+1'
        if mode=='hidden_row':ws.row_dimensions[3].hidden=True
        if mode=='numeric_text':ws['B3']='2'
        if mode=='typed_over_formula':
            for i in range(2,8):ws[f'B{i}']=f'=1+{i-2}'
            ws['B3']=2
        if mode=='unchecked_sheet_error':
            ws2=wb.create_sheet('Other');ws2['A1']='#REF!'
        wb.save(path)
    workbook(wsrc,'correct')
    xcase=[]
    for name in ('correct','numeric_change','explicit_error','uncached_formula','hidden_row','numeric_text','typed_over_formula','unchecked_sheet_error'):
        workbook(wcand,name)
        xcase.append({'case':name,'rowfox_value_compare':fox(lambda:compare(read_table(wsrc,'Summary'),read_table(wcand,'Summary'),'id',['amount'])),
                      'andon_excel_integrity':areport(p,{'book':'candidate.xlsx'},[{'excel.integrity':{'source':'book'}}])})
    for x in xcase: print('EXCEL',x['case'],x['rowfox_value_compare']['status'],x['andon_excel_integrity']['status'],flush=True)
    out={'python':platform.python_version(),'andon_git_commit':subprocess.check_output(['git','-C','source','rev-parse','HEAD'],text=True).strip(),
        'andon_source_version':'0.7.0 (pyproject; uninstalled source-tree public API)', 'rowfox_version':ROWFOX_VERSION,
        'pandas':pandas.__version__,'openpyxl':openpyxl.__version__,'data_sha256':sha(SOURCE),
        'dataset_rows':len(rows),'categories':cats,'shared_table_spec_checks':checks,'shared_table_cases':cases,'shared_table_summary':summary(cases),
        'shared_delivery_checks':group_checks,'shared_delivery_cases':dcases,'shared_delivery_summary':summary(dcases),
        'approved_edit_via_materialized_target_cases':ecases,'approved_edit_summary':summary(ecases),'source_pin_receipt_scope':pins,'excel_different_scopes':xcase}
    Path('results.json').write_text(json.dumps(out,indent=2)+'\n')
