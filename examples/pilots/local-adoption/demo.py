#!/usr/bin/env python3
"""Synthetic post-export fidelity exercises, not executions of upstream products."""
import csv
from decimal import Decimal
import json
from importlib.metadata import version
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

CASES = {
    'rigor': {
        'header': ['record_id','category','amount'], 'keys': ['record_id'], 'numeric': 'amount',
        'rows': [['1','Alpha','12.00'],['2','Beta','18.00'],['3','Alpha','22.00'],['4','Beta','8.00']],
        'changes': {0:'12.01',1:'17.99'},
    },
    'dataclean-ai': {
        'header': ['order_id','line_id','amount'], 'keys': ['order_id','line_id'], 'numeric': 'amount',
        'rows': [['ORD-003','1','375'],['ORD-004','1','425'],['ORD-004','2','100']],
        'changes': {0:'400',1:'400'},
    },
    'data-health-monitor': {
        'header': ['reading_id','sensor_id','timestamp','value'], 'keys': ['reading_id'], 'numeric': 'value',
        'rows': [[f'r{i+1}', f'sensor-{i//3+1}', f'2027-01-01T10:{(i%3)//2:02d}:{((i%3)%2)*30:02d}Z', str(10*(i+1))] for i in range(6)],
        'changes': {0:'11',1:'19'},
    },
}

def write(path, header, rows):
    with path.open('w', encoding='utf-8', newline='') as f:
        csv.writer(f).writerows([header,*rows])

def main():
    if version('rowfox')!='0.7.8':
        raise RuntimeError('Pilot is pinned to Rowfox 0.7.8')
    results=[]
    with tempfile.TemporaryDirectory(prefix='rowfox-three-pilots-') as t:
        root=Path(t)
        for attempt in (1,2):
            for name,case in CASES.items():
                header=case['header']; rows=case['rows']; col=header.index(case['numeric'])
                changed=[r.copy() for r in rows]
                for i,v in case['changes'].items(): changed[i][col]=v
                assert sum(Decimal(r[col]) for r in rows)==sum(Decimal(r[col]) for r in changed)
                approved=root/'approved.csv'; candidate=root/'candidate.csv'; write(approved,header,rows)
                for label,values,status,code in [('faithful',list(reversed(rows)),'PASS',0),('balanced_change',changed,'FAIL',1),('missing',rows[:-1],'FAIL',1),('duplicate',rows+[rows[0]],'INVALID',2)]:
                    write(candidate,header,values)
                    cmd=[sys.executable,'-m','rowfox','compare',str(approved),str(candidate),'--numeric',case['numeric'],'--json','--redact']
                    for key in case['keys']: cmd.extend(['--key',key])
                    p=subprocess.run(cmd,text=True,capture_output=True,timeout=30)
                    try: observed=json.loads(p.stdout)['status']
                    except (ValueError,KeyError): observed='UNAVAILABLE'
                    results.append(dict(attempt=attempt,case=name,control=label,expected=status,observed=observed,exit_code=p.returncode,passed=(observed==status and p.returncode==code)))
    print(json.dumps({'scope':'Local original synthetic fixtures; no upstream product, partner environment, or customer data; both repetitions on one host', 'rowfox':version('rowfox'),'python':platform.python_version(),'platform':platform.platform(),'passed':sum(r['passed'] for r in results),'total':len(results),'results':results},indent=2))
    return int(not all(r['passed'] for r in results))

if __name__=='__main__': raise SystemExit(main())
