"""Warm, rotated comparison of exact same input and count/digest policy."""
import importlib,importlib.util,json,os,statistics,tempfile,time,sys
from pathlib import Path
from lab.duckdb_duel import fixtures,db_gate,file_hash,KEY,NUM
g=importlib.import_module('rowfox.gate')
current=g._scan
p=Path(sys.argv[1]);spec=importlib.util.spec_from_file_location('baseline._scan',p)
baseline=importlib.util.module_from_spec(spec);spec.loader.exec_module(baseline)
def fox(module,a,b):
    g._scan=module
    try:return g.gate(a,b,KEY,NUM,engine='native')
    finally:g._scan=current
def run(n,profile):
    with tempfile.TemporaryDirectory() as td:
        a,b=fixtures(Path(td),n,profile)
        methods={'rowfox_072':lambda:fox(baseline,a,b),'rowfox_candidate':lambda:fox(current,a,b),'duckdb_4':lambda:db_gate(a,b,KEY,NUM,'range')}
        expected={'status':'FAIL','source_rows':n,'candidate_rows':n,'changed_rows':1,'matched_rows':n,'missing_rows':0,'added_rows':0,'columns_changed':False,'source_sha256':file_hash(a),'candidate_sha256':file_hash(b)}
        samples={k:[] for k in methods}
        for i in range(4):
            order=list(methods);order=order[i%3:]+order[:i%3]
            for k in order:
                start=time.perf_counter();result=methods[k]();ms=(time.perf_counter()-start)*1000
                assert all(result.get(key)==v for key,v in expected.items()),(k,result)
                if i:samples[k].append(round(ms,3))
        return {'rows':n,'profile':profile,'samples_ms':samples,'median_ms':{k:statistics.median(v) for k,v in samples.items()},'expected':expected}
os.environ['DUCKDB_THREADS']='4'
for n,profile in [(500000,'random'),(2000000,'random'),(2000000,'shuffled')]:
    print(json.dumps(run(n,profile)),flush=True)
