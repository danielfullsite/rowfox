"""End-to-end delivery-contract demonstration using public NOAA observations."""
import csv
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
import hashlib,json,tempfile
from lab.real_world import SOURCE, KEY, NUM, generate,write
from reportrift.core import run_contract, make_receipt, replay_receipt, InvalidInput

def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def dump(path, obj): path.write_text(json.dumps(obj,indent=2)+'\n',encoding='utf8')

def run():
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp); src=p/'source.csv';src.write_bytes(SOURCE.read_bytes())
        with src.open(newline='') as f:
            reader=csv.DictReader(f);rows=list(reader);fields=reader.fieldnames
        total=sum((Decimal(row['precipitation']) for row in rows),Decimal(0))
        groups=defaultdict(lambda:[Decimal(0),0])
        for row in rows:
            group=groups[row['weather']];group[0]+=Decimal(row['precipitation']);group[1]+=1
        grouped=[{'weather':k,'total':str(v[0]),'days':str(v[1])} for k,v in sorted(groups.items())]
        spec=p/'claims.json';dump(spec,[{'label':'Rainfall mm','op':'sum','column':'precipitation'},{'label':'Days','op':'count'}])
        cp=p/'contract.json'
        base={'source':'source.csv','source_sha256':digest(src)}
        dump(cp,{'version':1,'checks':[
            {**base,'id':'source-export','kind':'compare','candidate':'candidate.csv','key':KEY,'numeric':NUM},
            {**base,'id':'weather-breakdown','kind':'group','candidate':'summary.csv','by':['weather'],'amount':'precipitation','total':'total','count':'days'},
            {**base,'id':'reported-claims','kind':'claims','report':'report.md','spec':'claims.json','spec_sha256':digest(spec)},
        ]})
        pin=digest(cp)
        # Contract frozen before constructing a candidate. Digest is a lab control, not a human attestation.
        generate(p/'candidate.csv',rows,fields,'equal_total_transfer')
        bad=[r.copy() for r in grouped]
        bad[0]['total']=str(Decimal(bad[0]['total'])+1)
        bad[1]['total']=str(Decimal(bad[1]['total'])-1)
        write(p/'summary.csv',bad,['weather','total','days'])
        (p/'report.md').write_text(f'Rainfall mm: {total}\nDays: {len(rows)-1}\n')
        before=run_contract(cp,pin)
        receipt=p/'receipt.json';dump(receipt,make_receipt(before))
        replay=replay_receipt(cp,receipt,pin)
        generate(p/'candidate.csv',rows,fields,'identical')
        write(p/'summary.csv',grouped,['weather','total','days'])
        (p/'report.md').write_text(f'Rainfall mm: {total}\nDays: {len(rows)}\n')
        after=run_contract(cp,pin)
        try: replay_receipt(cp,receipt,pin); stale=False
        except InvalidInput: stale=True
        assert [x['result']['status'] for x in before['checks']]==['FAIL']*3
        assert all(x['result']['status']=='PASS' for x in after['checks'])
        assert replay['receipt_reproduced'] and stale
        return {'source_sha256':digest(src),'contract_sha256':pin,'source_rows':len(rows),'source_precipitation_mm':str(total),'scope':'Real historical records, authored candidate defects; demonstration contract pin, not external human approval.','before':before,'after':after,'failed_receipt_reproduced_exactly':True,'old_receipt_rejected_after_repair':stale}

if __name__=='__main__':print(json.dumps(run(),indent=2))
