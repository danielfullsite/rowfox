"""One million rows per input; independent generated-answer check."""
import csv,json,random,resource,tempfile,time
from pathlib import Path
from generic_csv_reference import report,digest
def main():
    n=1_000_000
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);a,b=root/'a.csv',root/'b.csv'
        order=list(range(n));random.Random(1401).shuffle(order)
        for p,seq,edit in [(a,range(n),False),(b,order,True)]:
            with p.open('w',encoding='utf8',newline='') as f:
                w=csv.writer(f);w.writerow(['region','id','value'])
                for i in seq:w.writerow(['á' if i%2 else '中',f'{i:07d}','updated' if edit and i%10==0 else 'quoted,"\nvalue'])
        del order
        before=[digest(a),digest(b)];sizes=[a.stat().st_size,b.stat().st_size]
        start=time.perf_counter();r=report(a,b,['region','id'],root);seconds=time.perf_counter()-start
        assert (r['source_rows'],r['candidate_rows'],r['matched_rows'],r['missing_rows'],r['added_rows'],r['changed_rows'],r['findings_total'])==(n,n,n,0,0,n//10,n//10)
        assert r['findings']==[{'code':'CHANGED_CELL','row':['中',f'{i:07d}'],'field':'value','expected':'quoted,"\nvalue','actual':'updated'} for i in range(0,50000,10)]
        assert before==[r['source_sha256'],r['candidate_sha256']]==[digest(a),digest(b)]
        assert not list(root.glob('rowfox-reference-*'))
        print(json.dumps({'schema':'rowfox-generic-scale-lab-v1','rows_per_input':n,'input_bytes':sizes,'input_sha256':before,'elapsed_seconds':seconds,'peak_process_rss_mib_including_generation':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,'oracle':'known generated composite keys, changes every tenth row, exact first 5000 findings, SHA256 and scratch cleanup','status':'PASS'},indent=2))
if __name__=='__main__':main()
