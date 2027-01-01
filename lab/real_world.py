"""Version-pinned comparison using actual NOAA daily weather observations.

Faults are injected and controls are authored; no AI-generated failure rate claim.
External tools are evaluated in their normal file-diff scope, not as safety tools.
"""
from __future__ import annotations

import copy
import csv
import hashlib
import importlib.metadata as md
import json
import tempfile
from decimal import Decimal
from pathlib import Path
import platform

from reportrift import __version__
from reportrift.core import compare, read_table, InvalidInput

HERE = Path(__file__).parent
SOURCE = HERE / 'data/seattle-weather.csv'
NUM = ['precipitation', 'temp_max', 'temp_min', 'wind']
KEY = 'date'
SOURCE_SHA = '0f38b53bdc1c42c5e5d484f33b9d4d7b229e0e59'

def write(path, rows, fields):
    with path.open('w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def generate(path, rows, fields, name):
    r = copy.deepcopy(rows)
    cols = fields[:]
    if name == 'row_reorder': r.reverse()
    elif name == 'column_reorder': cols.reverse()
    elif name == 'decimal_spelling':
        for row in r[:100]:
            for c in NUM: row[c] = str(Decimal(row[c]).quantize(Decimal('0.000')))
    elif name == 'equal_total_transfer':
        r[1]['precipitation'] = str(Decimal(r[1]['precipitation'])-1)
        r[2]['precipitation'] = str(Decimal(r[2]['precipitation'])+1)
    elif name == 'drop_zero_precipitation': r.pop(0)
    elif name == 'add_fake_day':
        extra = r[0].copy(); extra[KEY] = '2016-01-01'; r.append(extra)
    elif name == 'wrong_category': r[0]['weather'] = 'rain'
    elif name == 'max_temp_error': r[0]['temp_max'] = '99.0'
    elif name == 'wind_error': r[0]['wind'] = '0'
    elif name == 'missing_column':
        cols.remove('wind')
        for row in r: row.pop('wind')
    elif name == 'extra_column':
        cols.append('new')
        for row in r: row['new'] = ''
    elif name == 'duplicate_identical_key': r.append(r[0].copy())
    elif name == 'duplicate_conflicting_key':
        extra = r[0].copy(); extra['weather']='rain'; r.insert(0,extra)
    elif name == 'empty_key': r[0][KEY] = ''
    elif name == 'invalid_decimal': r[0]['wind'] = 'not-a-number'
    write(path, r, cols)
    if name == 'extra_cell':
        lines = path.read_text().splitlines();lines[1] += ',extra';path.write_text('\n'.join(lines)+'\n')
    elif name == 'duplicate_header':
        lines = path.read_text().splitlines();lines[0] += ',wind'
        lines[1:] = [line+','+row['wind'] for line,row in zip(lines[1:],r)]
        path.write_text('\n'.join(lines)+'\n')

CASES = {
    'identical':'PASS','row_reorder':'PASS','column_reorder':'PASS','decimal_spelling':'PASS',
    'equal_total_transfer':'FAIL','drop_zero_precipitation':'FAIL','add_fake_day':'FAIL',
    'wrong_category':'FAIL','max_temp_error':'FAIL','wind_error':'FAIL','missing_column':'INVALID','extra_column':'FAIL',
    'duplicate_identical_key':'INVALID','duplicate_conflicting_key':'INVALID','empty_key':'INVALID',
    'invalid_decimal':'INVALID','extra_cell':'INVALID','duplicate_header':'INVALID',
}

def rr(path):
    try:
        result=compare(read_table(SOURCE),read_table(path),KEY,NUM)
        return result['status']
    except InvalidInput: return 'INVALID'

def csvdiff(path):
    from csv_diff import load_csv, compare as diff
    try:
        with SOURCE.open(newline='',encoding='utf8') as a, path.open(newline='',encoding='utf8') as b:
            result = diff(load_csv(a, key=KEY, dialect='excel'), load_csv(b, key=KEY,dialect='excel'))
        return 'FAIL' if any(result.values()) else 'PASS'
    except (ValueError, KeyError, IndexError, TypeError, csv.Error): return 'INVALID'

def pandas_exact(path):
    """Competent DIY solution for this explicit contract, not pandas defaults."""
    import pandas as pd
    def load(file):
        with file.open(newline='',encoding='utf8') as f:
            reader = csv.reader(f,strict=True); header=next(reader)
            if len(set(header)) != len(header): raise ValueError('Duplicate header')
            if any(len(row)!=len(header) for row in reader): raise ValueError('Ragged row')
        frame=pd.read_csv(file,dtype=str,keep_default_na=False)
        if KEY not in frame or frame[KEY].eq('').any() or frame[KEY].duplicated().any(): raise ValueError('Bad key')
        for c in NUM:
            if c not in frame: raise ValueError('Missing required numeric column')
            frame[c]=frame[c].map(Decimal)
        return frame.set_index(KEY).sort_index().sort_index(axis=1)
    try:
        a,b=load(SOURCE),load(path)
        return 'PASS' if a.equals(b) else 'FAIL'
    except (ValueError,ArithmeticError,KeyError,pd.errors.ParserError,csv.Error): return 'INVALID'

def run():
    raw=SOURCE.read_bytes()
    assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==SOURCE_SHA
    with SOURCE.open(newline='',encoding='utf8') as f:
        reader=csv.DictReader(f);rows=list(reader);fields=reader.fieldnames
    assert len(rows)==1461 and len({r[KEY] for r in rows}) == len(rows)
    results=[]
    with tempfile.TemporaryDirectory() as root:
        for name, expected in CASES.items():
            path=Path(root)/'candidate.csv'
            generate(path, rows, fields, name)
            results.append({'case':name,'expected':expected,'reportrift':rr(path),'csv_diff':csvdiff(path),'pandas_diy':pandas_exact(path)})
    tools=['reportrift','csv_diff','pandas_diy']
    summary={}
    for tool in tools:
        summary[tool]={
            'exact_status':sum(r[tool]==r['expected'] for r in results),
            'correct_accept_or_block':sum((r[tool]=='PASS')==(r['expected']=='PASS') for r in results),
            'unsafe_pass':sum(r[tool]=='PASS' and r['expected']!='PASS' for r in results),
            'false_alarm':sum(r[tool]!='PASS' and r['expected']=='PASS' for r in results),
            'invalid_recognized':sum(r[tool]=='INVALID' and r['expected']=='INVALID' for r in results),
        }
    return {'dataset':{'title':'Seattle daily weather, 2012–2015','source_rows':len(rows),'columns':len(fields),'source_bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'upstream_commit':'a735a05fc80c88d30a3deed8496cd4e18025103c','upstream_blob':SOURCE_SHA},'scope':'Real NOAA-derived rows; all controls and mutations authored; not actual AI failures. Exact acceptance policy is numeric-aware, unique-key, strict CSV. csv-diff is a literal diff, not a validator. pandas DIY is a capable custom implementation.','versions':{'python':platform.python_version(),'csv-diff':md.version('csv-diff'),'pandas':md.version('pandas'),'reportrift':__version__},'summary':summary,'cases':results}

if __name__ == '__main__':
    data=run()
    print(json.dumps(data,indent=2))
    assert data['summary']['reportrift']['exact_status']==len(CASES)
