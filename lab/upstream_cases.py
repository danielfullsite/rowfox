"""Public issue reproductions; never contacts upstream or executes remote code."""
import csv
import importlib.metadata as md
import json
import tempfile
import warnings
from pathlib import Path
from reportrift.core import compare, read_table, InvalidInput

def gate(source, candidate, key):
    try: return {'status':compare(read_table(source), read_table(candidate),key,[])['status']}
    except InvalidInput as e:return {'status':'INVALID','reason':str(e)}

def run():
    from csv_diff import load_csv,compare as diff
    import pandas as pd
    results=[]
    with tempfile.TemporaryDirectory() as root:
        a,b=Path(root)/'source.csv',Path(root)/'candidate.csv'
        # Minimal public issue #31: both inputs have duplicate keys; candidate has a short row.
        a.write_text('a,b,c,d\n1,2,3,4\n1,2,3,4\n3,2,3,4',encoding='utf8')
        b.write_text('a,b,c,d\n1,2,3,4\n1,2,3\n3,2,3,4',encoding='utf8')
        with a.open() as x,b.open() as y: observed=diff(load_csv(x,key='a'),load_csv(y,key='a'))
        results.append({'issue':'https://github.com/simonw/csv-diff/issues/31','fixture':'Published reproducer','csv_diff':observed,'reportrift':gate(a,b,'a')})
        # Add unambiguous independent unique-key control and verify an identical duplicate is blocked.
        a.write_text('a,b,c,d\n1,2,3,4\n3,2,3,4',encoding='utf8')
        b.write_text(a.read_text()+'\n1,2,3,4',encoding='utf8')
        with a.open() as x,b.open() as y: observed=diff(load_csv(x,key='a'),load_csv(y,key='a'))
        results.append({'issue':'https://github.com/simonw/csv-diff/issues/31','fixture':'Independent identical-duplicate control','csv_diff':observed,'reportrift':gate(a,b,'a')})
        b.write_text(a.read_text(),encoding='utf8')
        results.append({'issue':'https://github.com/simonw/csv-diff/issues/31','fixture':'Clean unique-key control','reportrift':gate(a,b,'a')})
        # Public pandas #33037 exact malformed fixture; compare reconstructed expected rectangular table.
        a.write_text('col1_name,col2_name,col3_name\n0,1,2\n4,5,6\n6,7,8\n',encoding='utf8')
        b.write_text('col1_name,col2_name,col3_name\n0,1,2,X\n4,5,6,\n6,7,8\n',encoding='utf8')
        with warnings.catch_warnings(record=True) as ws:
            warnings.simplefilter('always')
            frame=pd.read_csv(b,index_col=False)
        results.append({'issue':'https://github.com/pandas-dev/pandas/issues/33037','fixture':'Published malformed input, rectangular control','pandas_rows':frame.values.tolist(),'warnings':[str(w.message) for w in ws],'reportrift':gate(a,b,'col1_name')})
        b.write_text(a.read_text(),encoding='utf8')
        results.append({'issue':'https://github.com/pandas-dev/pandas/issues/33037','fixture':'Clean rectangular control','reportrift':gate(a,b,'col1_name')})
    assert results[0]['csv_diff']['columns_removed']==['d']
    assert not any(results[1]['csv_diff'].values())
    assert results[0]['reportrift']['status']==results[1]['reportrift']['status']==results[3]['reportrift']['status']=='INVALID'
    assert results[2]['reportrift']['status']==results[4]['reportrift']['status']=='PASS'
    return {'versions':{'csv-diff':md.version('csv-diff'),'pandas':md.version('pandas')},'cases':results}

if __name__=='__main__':
    print(json.dumps(run(),indent=2))
