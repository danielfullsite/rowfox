import csv,random,tempfile,subprocess,json,pathlib
from rowfox import core
root=pathlib.Path(__file__).resolve().parent
r=random.Random(1401)
def write(p,cols,rows):
    with p.open('w',encoding='utf8',newline='') as f:
        w=csv.writer(f);w.writerow(cols);w.writerows(rows)
def run(a,b,d,keys):
    p=subprocess.run([root/'generic_partition',a,b,d,*keys],capture_output=True,text=True)
    return p.returncode,json.loads(p.stdout)
cols=['region','id','text','value','other']
cases=0
with tempfile.TemporaryDirectory(dir=root) as d:
    a,b=[pathlib.Path(d)/name for name in ('a.csv','b.csv')]
    for n in [50,20000]:
      rows=[[str(i%3),str(i),['a,b','é','x\r\ny','"abc"','  ',''][i%6],str(i%7),str(i%13)] for i in range(n)]
      for keys in [['id'],['region','id']]:
       for scenario in ['same','dense','mixed','none']:
        x=[row[:] for row in rows];y=[row[:] for row in rows]
        if scenario=='dense':
            for row in y:row[-1]='z';row[-2]='q'
        if scenario=='mixed':
            y=y[5:]+[['Z','new','n','x','y']]
            for row in y[::7]:row[-1]='changed'
        if scenario=='none':y=[['Z','new','n','x','y']]
        r.shuffle(x);r.shuffle(y);write(a,cols,x);write(b,cols,y)
        expected=core.compare_files(a,b,keys if len(keys)>1 else keys[0],[])
        exit,actual=run(a,b,d,keys)
        assert exit==(1 if expected['status']=='FAIL' else 0),(exit,actual)
        for k in ['status','source_rows','candidate_rows','matched_rows','missing_rows','added_rows','changed_rows','source_sha256','candidate_sha256','findings']:
            assert actual[k]==expected[k],(k,scenario)
        assert actual['findings_total']==expected.get('findings_total',len(expected['findings']))
        cases+=1
    for invalid in ('duplicate','blank','width','header','malformed'):
        write(a,cols,rows[:5]);write(b,cols,rows[:5])
        if invalid=='duplicate':write(b,cols,rows[:5]+rows[:1])
        if invalid=='blank':write(b,cols,[[' ','0','x','x','x']])
        if invalid=='width':write(b,cols,[['a','b']])
        if invalid=='header':write(b,['region','id','text','value','value'],rows[:5])
        if invalid=='malformed':b.write_text('region,id,text,value,other\nA,0,"x\n')
        exit,actual=run(a,b,d,['region','id']);assert exit==2 and actual['status']=='INVALID',(invalid,actual)
        cases+=1
print('exact projected report and invalid cases:',cases)
