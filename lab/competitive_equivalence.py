"""Full result regression on all non-dense acceptance cases."""
import json
from lab.competitive import suite
from rowfox.core import compare,read_table,InvalidInput
def run():
    rows=[]
    for name,expected,a,b,key,numeric in suite():
        try:r=compare(read_table(a),read_table(b),key,numeric)
        except InvalidInput as e:r={'status':'INVALID','reason':str(e)}
        rows.append({'case':name,'result':r})
    return rows
if __name__=='__main__': print(json.dumps(run(),indent=2,sort_keys=True))
