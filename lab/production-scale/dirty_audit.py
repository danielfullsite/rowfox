from pathlib import Path
import csv, hashlib, json, subprocess, sys, tempfile, html, time
from collections import Counter
from decimal import Decimal
LAB=Path(__file__).resolve().parent
ROOT=LAB.parents[1]
OUT=LAB/'artifacts'
OUT.mkdir(exist_ok=True)

def run(a,b,args,expect,case):
    cmd=[sys.executable,'-m','rowfox','compare',str(a),str(b),'--json',*args]
    p=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True)
    try:r=json.loads(p.stdout)
    except ValueError:r={'status':'INVALID','raw':p.stdout,'stderr':p.stderr}
    assert p.returncode==expect,(case,expect,p.returncode,r)
    return {'case':case,'expected':expect,'exit':p.returncode,'summary':{k:r[k] for k in ('status','source_rows','candidate_rows','matched_rows','changed_rows','missing_rows','added_rows','findings_truncated','findings_total') if k in r},'findings':r.get('findings',[])[:4]}

def csvbytes(s,enc='utf8'):return s.encode(enc)

def case_matrix():
    cases=[
    ('literal_decimal_spelling', 'id,amount\nA,10\n','id,amount\nA,10.00\n',['--key','id'],1),
    ('explicit_decimal_spelling','id,amount\nA,10\n','id,amount\nA,10.00\n',['--key','id','--numeric','amount'],0),
    ('within_explicit_tolerance','id,amount\nA,10.00\n','id,amount\nA,10.009\n',['--key','id','--numeric','amount','--tolerance','0.01'],0),
    ('at_tolerance_boundary','id,amount\nA,10.00\n','id,amount\nA,10.01\n',['--key','id','--numeric','amount','--tolerance','0.01'],0),
    ('outside_tolerance','id,amount\nA,10.00\n','id,amount\nA,10.011\n',['--key','id','--numeric','amount','--tolerance','0.01'],1),
    ('leading_zero_id','id,v\n001,5\n','id,v\n1,5\n',['--key','id'],1),
    ('literal_NA_vs_empty','id,v\nA,NA\n','id,v\nA,\n',['--key','id'],1),
    ('nbsp_vs_space','id,v\nA,x\u00a0y\n','id,v\nA,x y\n',['--key','id'],1),
    ('zero_width_space','id,v\nA,x\u200by\n','id,v\nA,xy\n',['--key','id'],1),
    ('unicode_canonical_spelling','id,v\nA,caf\u00e9\n','id,v\nA,cafe\u0301\n',['--key','id'],1),
    ('locale_decimal_needs_policy','id,v\nA,"1,000.00"\n','id,v\nA,1000\n',['--key','id','--numeric','v'],2),
    ('ambiguous_date_literal','id,date\nA,01/02/2027\n','id,date\nA,2027-02-01\n',['--key','id'],1),
    ('duplicate_key','id,v\nA,1\nA,1\n','id,v\nA,1\nA,1\n',['--key','id'],2),
    ('composite_key_disambiguates','store,id,v\nA,1,5\nB,1,6\n','store,id,v\nB,1,6\nA,1,5\n',['--key','store','--key','id'],0),
    ('duplicate_composite','store,id,v\nA,1,5\nA,1,6\n','store,id,v\nA,1,5\nA,1,6\n',['--key','store','--key','id'],2),
    ('quoted_multiline_utf8','id,v\nA,"San\nPedro 😀"\n','id,v\nA,"San\nPedro 😀"\n',['--key','id'],0),
    ('utf8_bom',b'\xef\xbb\xbfid,v\nA,x\n',b'id,v\nA,x\n',['--key','id'],0),
    ('latin1_not_silently_guessed','id,v\nA,café\n'.encode('latin1'),'id,v\nA,café\n',['--key','id'],2),
    ('utf16_not_silently_guessed','id,v\nA,café\n'.encode('utf16'),'id,v\nA,café\n',['--key','id'],2),
    ('malformed_width','id,v\nA,x,y\n','id,v\nA,x\n',['--key','id'],2),
    ('formula_like_text_literal','id,v\nA,=1+1\n','id,v\nA,2\n',['--key','id'],1),
    ('global_tolerance_can_mask_another_column','id,price,tax\nA,10,2\n','id,price,tax\nA,10.009,2.009\n',['--key','id','--numeric','price','--numeric','tax','--tolerance','0.01'],0),
    ]
    results=[]
    with tempfile.TemporaryDirectory() as t:
        a,b=Path(t)/'source.csv',Path(t)/'candidate.csv'
        for name,x,y,args,expected in cases:
            a.write_bytes(x.encode() if isinstance(x,str) else x);b.write_bytes(y.encode() if isinstance(y,str) else y)
            results.append(run(a,b,args,expected,name))
    return results

def make_report():
    with tempfile.TemporaryDirectory() as t:
        a,b=Path(t)/'source.csv',Path(t)/'candidate.csv'
        fields=['id','region','tax','amount','memo']
        with a.open('w',newline='') as af,b.open('w',newline='') as bf:
            aa=csv.writer(af);bb=csv.writer(bf);aa.writerow(fields);bb.writerow(fields)
            for i in range(1,50001):
                tax='16.00'; amt='100.00'; note='Order'
                aa.writerow([f'{i:06}', 'MX',tax,amt,note]);bb.writerow([f'{i:06}','MX','0.00' if 1000<=i<1042 else tax, '180.00' if i==5000 else '20.00' if i==5001 else amt,note])
        start=time.perf_counter();p=subprocess.run([sys.executable,'-m','rowfox','compare',str(a),str(b),'--key','id','--numeric','tax','--numeric','amount','--json'],cwd=ROOT,capture_output=True,text=True); elapsed=time.perf_counter()-start
        assert p.returncode==1,p.stderr
        r=json.loads(p.stdout); f=r['findings']; assert len(f)==44 and r['changed_rows']==44 and r['source_rows']==r['candidate_rows']==50000,(len(f),r.keys())
        groups=Counter((x['field'],'became zero' if x['actual'] in ('0','0.00') else 'value changed') for x in f)
        assert groups[('tax','became zero')]==42 and groups[('amount','value changed')]==2
        r['grouped_findings']=[{'field':k[0],'pattern':k[1],'count':v} for k,v in groups.items()];r['elapsed_seconds']=round(elapsed,4);r['fixture']='50,000 synthetic invoices; 42 tax values set to zero and two compensating amount changes; not production data.'
        (OUT/'report-evidence.json').write_text(json.dumps(r,indent=2)+'\n')
        esc=lambda s:html.escape(str(s))
        body=''.join(f'<tr><td>{esc(x["row"])}</td><td>{esc(x["field"])}</td><td>{esc(x["expected"])}</td><td class="bad">{esc(x["actual"])}</td><td>{esc(x["code"])}</td></tr>' for x in f)
        h='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Rowfox · Delivery review</title><style>body{background:#111214;color:#fff9ef;font:16px system-ui;margin:0}main{max-width:1050px;margin:auto;padding:44px 24px}.logo{color:#ff561c;font:bold 18px monospace;letter-spacing:.1em}.flag{color:#ff561c;font-weight:800}.hero{font-size:clamp(30px,6vw,62px);letter-spacing:-.045em;margin:.4em 0}.muted{color:#b5b8bd}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:12px;margin:24px 0}.card{border:1px solid #383b41;background:#181a1d;padding:20px;border-radius:12px}.num{display:block;font-size:34px;font-weight:bold}.alert{border-left:4px solid #ff561c;background:#211915;padding:16px 20px;margin-bottom:24px}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}th{text-align:left;background:#292b2f}td,th{padding:12px;border-bottom:1px solid #36383d}.bad{color:#ffb199;background:#3b1b14;font-weight:700}.scroll{overflow:auto}.action{color:#ff784e}a{color:#ff784e}.foot{padding-top:24px;color:#b5b8bd;font-size:13px}</style><main><div class="logo">ROWFOX / DELIVERY REVIEW</div><h1 class="hero"><span class="flag">FAIL.</span> The file looks right. It isn't.</h1><p class="muted">50,000 synthetic invoices · strict source comparison · no model or network required</p><div class="cards"><div class="card"><span class="num">50,000</span> rows compared</div><div class="card"><span class="num flag">44</span> changed cells</div><div class="card"><span class="num">0</span> missing / added rows</div><div class="card"><span class="num">0</span> net amount change</div></div><div class="alert"><strong>42 tax values changed to zero</strong><br>Tax total: 800,000 → 799,328 (−672).<br><strong>Two amount changes cancel out</strong><br>Amount total: 5,000,000 → 5,000,000; rows 005000 and 005001 changed by opposite 80 amounts.</div><p>Next action: review the highlighted cells against the approved source, regenerate the candidate, and rerun the original checks. Do not change the source or policy to make this pass.</p><h2>Exact differences <span class="muted">44 / 44</span></h2><div class="scroll"><table><thead><tr><th>ID</th><th>Field</th><th>Expected</th><th>Actual</th><th>Evidence</th></tr></thead><tbody>'''+body+'''</tbody></table></div><p class="foot">This is an experimental HTML prototype over actual Rowfox JSON output. Synthetic faults, not live customer data. No XLSX file is modified; no formulas are executed. Exact grouping by observed field and value, not inferred causes. If findings are truncated, the full report must show incomplete coverage rather than mark every difference.</p></main></html>'''
        (OUT/'Rowfox-Delivery-Review.html').write_text(h,encoding='utf8');return r
if __name__=='__main__':
    cases=case_matrix(); (OUT/'dirty-results.json').write_text(json.dumps({'source_checkout':'7b45cf15389d400f70cb384cc03fd5a051e9cd1f','cases':cases,'correct':len(cases),'total':len(cases),'scope':'Synthetic controls, current source checkout; correct means expected fail-closed policy, not every dirty format supported.'},indent=2)+'\n');r=make_report();print('Dirty matrix',len(cases),'/',len(cases),'expected outcomes');print('Report',r['source_rows'],r['changed_rows'],r['grouped_findings'],r['totals'],r['elapsed_seconds'])
