#!/usr/bin/env python3
"""Two synthetic batches; no cloud, no actual customer data, no Guard modifications."""
import csv, json, pathlib, subprocess, sys, tempfile

def write(p, rows):
    with p.open('w', newline='', encoding='utf8') as f:
        csv.writer(f).writerows([['order_id','amount_minor'], *rows])

def main():
    result=[]
    with tempfile.TemporaryDirectory(prefix='rowfox-local-pilot-') as d:
        root=pathlib.Path(d)
        for n, amounts in enumerate([(120,235,800),(96,421,110)],1):
            rows=[(f'b{n}-01',amounts[0]),(f'b{n}-02',amounts[1]),(f'b{n}-03',amounts[2])]
            swapped=[(rows[0][0], amounts[1]),(rows[1][0], amounts[0]),rows[2]]
            assert sum(r[1] for r in swapped)==sum(amounts)
            write(root/'reference.csv',rows)
            fixtures={'faithful':(list(reversed(rows)),0,'PASS'),'balanced_swap':(swapped,1,'FAIL'),'missing':(rows[:-1],1,'FAIL'),'duplicate':(rows+[rows[0]],2,'INVALID')}
            for case,(records,code,status) in fixtures.items():
                write(root/'candidate.csv', records)
                c=subprocess.run([sys.executable,str(pathlib.Path(__file__).with_name('verify.py')), '--root',str(root),'--source','reference.csv','--candidate','candidate.csv','--key','order_id','--numeric','amount_minor'],capture_output=True,text=True, timeout=100)
                try: actual=json.loads(c.stdout)['status']
                except Exception: actual='UNAVAILABLE'
                result.append({'batch':n,'case':case,'expected':status,'observed':actual,'exit_code':c.returncode,'ok':c.returncode==code and actual==status})
    print(json.dumps({'scope':'local synthetic Rowfox MCP only; not a HOL Guard execution','results':result,'passed':sum(r['ok'] for r in result),'total':len(result)},indent=2))
    return 0 if all(r['ok'] for r in result) else 1

if __name__=='__main__': raise SystemExit(main())
