"""Experimental closed-bundle workflow. Synthetic inputs, no signature or sandbox."""
import hashlib, json, shutil, tempfile, time, sys
from pathlib import Path
from rowfox import __version__
from rowfox.core import run_contract, make_receipt, replay_receipt, InvalidInput

FIXED = ('export.csv', 'report.md')
TRUSTED = ('source.csv', 'claims.json', 'contract.json')
LIMIT = 16 * 1024 * 1024
EXIT = {'PASS':0, 'FAIL':1, 'INVALID':2}

def canonical(o): return (json.dumps(o, sort_keys=True, ensure_ascii=True, separators=(',',':'))+'\n').encode()
def digest(b): return hashlib.sha256(b).hexdigest()
def read_plain(p):
    if p.is_symlink() or not p.is_file() or p.stat().st_size > LIMIT:
        raise ValueError('not a bounded regular file: '+p.name)
    b=p.read_bytes()
    if len(b)>LIMIT: raise ValueError('size limit: '+p.name)
    return b

def stage(approved, candidate, pin, dst):
    for root in (approved,candidate):
        if root.is_symlink() or not root.is_dir(): raise ValueError('expected separate directories')
    if approved.resolve()==candidate.resolve(): raise ValueError('producer and approval must be separate')
    policy=read_plain(approved/'policy.json')
    if digest(policy)!=pin: raise ValueError('approval policy digest mismatch')
    p=json.loads(policy)
    if set(p)!={'version','contract_sha256','outputs'} or p['version']!=1 or p['outputs']!=list(FIXED):
        raise ValueError('unsupported proof policy')
    if {x.name for x in candidate.iterdir()}!=set(FIXED): raise ValueError('closed output inventory mismatch')
    inventory={}
    for name in TRUSTED:
        b=read_plain(approved/name); (dst/name).write_bytes(b)
    if digest((dst/'contract.json').read_bytes())!=p['contract_sha256']:
        raise ValueError('contract digest mismatch')
    for name in FIXED:
        b=read_plain(candidate/name); (dst/name).write_bytes(b); inventory[name]={'bytes':len(b),'sha256':digest(b)}
    return p,inventory

def evaluate(approved,candidate,pin):
    try:
        with tempfile.TemporaryDirectory(prefix='rowfox-proof-') as tmp:
            d=Path(tmp);p,inventory=stage(approved,candidate,pin,d)
            r=run_contract(d/'contract.json',p['contract_sha256'])
            receipt=make_receipt(r);rp=d/'receipt.json';rp.write_bytes(canonical(receipt))
            replay=replay_receipt(d/'contract.json',rp,p['contract_sha256'])
            if not replay['receipt_reproduced'] or replay['status']!=r['status']:
                raise ValueError('receipt replay mismatch')
            return {'schema':'rowfox.proof.experimental.v1','engine_version':__version__, 'policy_sha256':pin,
                    'status':r['status'],'inventory':inventory,'receipt':receipt,'replay_reproduced':True}
    except (InvalidInput,ValueError,OSError) as exc:
        return {'schema':'rowfox.proof.experimental.v1','status':'INVALID','reason':str(exc)}
def verify_saved(approved,candidate,pin,saved):
    current=evaluate(approved,candidate,pin)
    return current['status'] if current['status']!='INVALID' and canonical(current)==canonical(saved) else 'INVALID'

def fixtures(root):
    a=root/'approval';a.mkdir();c=root/'candidate';c.mkdir()
    raw=b'id,amount\nA,90\nB,10\nC,100\n'
    (a/'source.csv').write_bytes(raw)
    spec=[{'label':'Revenue','op':'sum','column':'amount'},{'label':'Orders','op':'count'}]
    (a/'claims.json').write_bytes(canonical(spec))
    contract={'version':1,'checks':[{'id':'rows','kind':'compare','source':'source.csv','source_sha256':digest(raw),'candidate':'export.csv','key':'id','numeric':['amount'],'tolerance':'0'}, {'id':'claims','kind':'claims','source':'source.csv','source_sha256':digest(raw),'report':'report.md','spec':'claims.json','spec_sha256':digest((a/'claims.json').read_bytes())}]}
    (a/'contract.json').write_bytes(canonical(contract))
    policy={'version':1,'contract_sha256':digest((a/'contract.json').read_bytes()),'outputs':list(FIXED)}
    (a/'policy.json').write_bytes(canonical(policy))
    pin=digest((a/'policy.json').read_bytes())  # Simulated reviewer retained before candidate bytes exist.
    (c/'export.csv').write_bytes(raw); (c/'report.md').write_text('Revenue: 200\nOrders: 3\n',encoding='utf8')
    return a,c,pin

def run_cases():
    cases=[]
    def scenario(name,expected,modify=lambda a,c:None):
        with tempfile.TemporaryDirectory() as tmp:
            a,c,pin=fixtures(Path(tmp)); modify(a,c); result=evaluate(a,c,pin)
            assert result['status']==expected,(name,result)
            cases.append({'case':name,'expected':expected,'actual':result['status'],'reason':result.get('reason'),'replay':result.get('replay_reproduced')})
    scenario('approved delivery','PASS')
    scenario('reordered rows','PASS',lambda a,c:(c/'export.csv').write_text('id,amount\nC,100\nA,90\nB,10\n'))
    scenario('approved decimal equivalence','PASS',lambda a,c:(c/'export.csv').write_text('id,amount\nA,90.00\nB,10.0\nC,100\n'))
    scenario('same total, two swapped IDs','FAIL',lambda a,c:(c/'export.csv').write_text('id,amount\nA,10\nB,90\nC,100\n'))
    scenario('missing row','FAIL',lambda a,c:(c/'export.csv').write_text('id,amount\nB,10\nC,100\n'))
    scenario('incorrect report claim','FAIL',lambda a,c:(c/'report.md').write_text('Revenue: 201\nOrders: 3\n'))
    scenario('undeclared extra output','INVALID',lambda a,c:(c/'other-report.md').write_text('Revenue: 999\n'))
    scenario('missing report','INVALID',lambda a,c:(c/'report.md').unlink())
    scenario('renamed output','INVALID',lambda a,c:(c/'report.md').rename(c/'report.txt'))
    scenario('directory masquerading as report','INVALID',lambda a,c:((c/'report.md').unlink(),(c/'report.md').mkdir()))
    scenario('duplicate identity','INVALID',lambda a,c:(c/'export.csv').write_text('id,amount\nA,90\nA,10\nC,100\n'))
    scenario('approved source changed','INVALID',lambda a,c:(a/'source.csv').write_text('id,amount\nA,1\nB,10\nC,100\n'))
    scenario('policy changed','INVALID',lambda a,c:(a/'policy.json').write_text('{}'))
    with tempfile.TemporaryDirectory() as tmp:
        a,c,pin=fixtures(Path(tmp)); good=evaluate(a,c,pin);assert good['status']=='PASS'
        assert verify_saved(a,c,pin,good)=='PASS'
        cases.append({'case':'recipient recomputes fresh proof','expected':'PASS','actual':'PASS'})
        forged=json.loads(canonical(good));forged['inventory']['export.csv']['sha256']='0'*64
        assert verify_saved(a,c,pin,forged)=='INVALID'
        cases.append({'case':'recipient rejects edited envelope','expected':'INVALID','actual':'INVALID'})
        (c/'export.csv').write_text('id,amount\nC,100\nA,90\nB,10\n')
        assert evaluate(a,c,pin)['status']=='PASS' and verify_saved(a,c,pin,good)=='INVALID'
        cases.append({'case':'old evidence rejects harmless reordered bytes','expected':'INVALID','actual':'INVALID'})
    # Compare the released contract's narrower declaration, not a competing engine.
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);a,c,pin=fixtures(root);(c/'other-report.md').write_text('Revenue: 999\n')
        plain=root/'plain';plain.mkdir()
        for name in TRUSTED: shutil.copyfile(a/name,plain/name)
        for x in c.iterdir():shutil.copyfile(x,plain/x.name)
        contract_pin=digest((a/'contract.json').read_bytes())
        existing=run_contract(plain/'contract.json',contract_pin)
        assert existing['status']=='PASS' and evaluate(a,c,pin)['status']=='INVALID'
        contrast={'declared_contract':'PASS','closed_bundle':'INVALID','meaning':'Existing contract correctly checks only named files. The prototype additionally rejects unreviewed files in the declared delivery directory.'}
    return {'scope':'synthetic local, source checkout 28106e87 portable Python; no model, certification, independent user or competitor benchmark',
            'case_count':len(cases),'matched':sum(x['expected']==x['actual'] for x in cases),'cases':cases,'contrast':contrast}
def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    cmds=parser.add_subparsers(dest='command')
    demo=cmds.add_parser('demo',help='create a new synthetic example directory')
    demo.add_argument('directory',type=Path)
    for name in ('check','replay'):
        command=cmds.add_parser(name)
        command.add_argument('--approved',required=True,type=Path)
        command.add_argument('--candidate',required=True,type=Path)
        command.add_argument('--pin',required=True)
        command.add_argument('--proof',required=True,type=Path)
    cmds.add_parser('test')
    args=parser.parse_args()
    if args.command in (None,'test'):
        print(json.dumps(run_cases(),indent=2,ensure_ascii=False));return 0
    if args.command=='demo':
        args.directory.mkdir(exist_ok=False);a,c,pin=fixtures(args.directory)
        print(pin);return 0
    if args.command=='check':
        # Write exclusively outside both input directories, so verifying never modifies inputs.
        target=args.proof.resolve()
        if any(target.is_relative_to(x.resolve()) for x in (args.approved,args.candidate)):
            parser.error('proof must be outside both input directories')
        result=evaluate(args.approved,args.candidate,args.pin)
        with target.open('xb') as f:f.write(canonical(result))
        print(result['status']);return EXIT[result['status']]
    try: saved=json.loads(read_plain(args.proof))
    except (OSError,ValueError): print('INVALID');return 2
    status=verify_saved(args.approved,args.candidate,args.pin,saved)
    print(status);return EXIT[status]

if __name__=='__main__':
    raise SystemExit(main())
