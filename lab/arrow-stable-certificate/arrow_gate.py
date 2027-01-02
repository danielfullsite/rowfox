"""Strict validation of 12 independent runner blocks per OS.
Requires actual downloaded artifacts, metadata and verified GitHub digests.
Not a benchmark launcher; no missing/partial result can become PASS.
"""
import argparse,csv,hashlib,json,random,statistics as st,zipfile
from pathlib import Path
from math import comb
METHODS=('rowfox','polars','duckdb','pandas')
OSES=('linux','macos','windows')
FILES=['21179faeb974a43f3f578c10c43a5eefe5839ba1b0395afd8e587cf9714bc3f6','aa6c4cee311881ed9af5f14e1536b027cfb25bcbfb473b034e99fc1448f4411f']
REPORT='a785c29c6db623d6f309f98b7fae9a6093ae2b3dfb1ec217843f02337e75396c'
VERSIONS={'numpy':'2.3.5','pyarrow':'25.0.1','polars':'1.31.0','duckdb':'1.3.2','pandas':'2.2.3'}
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def audit(root,manifest):
    issues=[];data=[];seen=set();workers=set();frozen=None;harness=None;runner_metadata=[]
    planned={(os,b) for os in OSES for b in range(1,13)}
    observed={(e['platform'],e['block']) for e in manifest['blocks']}
    if observed!=planned or len(manifest['blocks'])!=len(planned):
        issues.append('Missing or duplicate scheduled runner blocks')
    for e in manifest['blocks']:
        os,b=e['platform'],e['block']
        try:
            # Metadata must be collected independently from GitHub API.
            assert e['job_id'] not in seen and e['job_conclusion']=='success'
            seen.add(e['job_id'])
            assert e['head_sha']==manifest['frozen_commit']
            assert e['worker_id'] and e['worker_id'] not in workers
            workers.add(e['worker_id'])
            assert e['runner_kind']=='standard-public-hosted' and e['checks_passed'] is True
            p=root/e['filename'];assert p.is_file() and digest(p)==e['artifact_sha256']
            with zipfile.ZipFile(p) as z:
                assert z.testzip() is None
                s=json.loads(z.read('summary.json'))
                ctrl=json.loads(z.read('controls.json'));meta=json.loads(z.read('runner.json'));fp=json.loads(z.read('certificate-fingerprints.json'))
                required={'frozen checkout & first attempt','frozen certificate harness','install','build','test_crc.py','test_native_match.py','test_mixed_match.py','test_direct_arrow_v2.py','test_file_controls.py','test_opt_controls.py','test_mixed_engine.py'}
                assert ctrl['status']=='PASS' and len(ctrl['checks'])==len(required) and {c['name'] for c in ctrl['checks'] if c['ok']}==required
                assert meta['head']==meta['checked_out_commit']==manifest['frozen_commit'] and meta['run_attempt']=='1'
                assert str(meta['run_id'])==str(manifest['run_id']) and str(s['run_id'])==str(manifest['run_id']) and s['run_attempt']=='1' and s['runner_block']==b
                assert meta['runner_os'].lower()==os
                if harness is None:harness=fp
                assert fp==harness
                runner_metadata.append(dict(platform=os,block=b,metadata=meta,worker_id=e['worker_id']))
                assert s['status']=='EXACT_PASS' and s['source_commit']==manifest['frozen_commit']
                assert s['rows_per_file']==100_000_000 and s['trials']==2 and s['buckets']==128 and s['versions']==VERSIONS
                first=list(METHODS);random.Random(1902).shuffle(first);offset=(b-1)%4;first=first[offset:]+first[:offset]
                assert s['method_orders']==e['planned_method_orders']==[first,list(reversed(first))]
                assert s['frozen_sha256']=={n:fp[n] for n in s['frozen_sha256']}
                if frozen is None:frozen=s['frozen_sha256']
                assert s['frozen_sha256']==frozen
                assert len(s['results'])==8 and {(r['trial'],r['method']) for r in s['results']}=={(t,m) for t in (1,2) for m in METHODS}
                for r in s['results']:
                    t,m=r['trial'],r['method'];q=r['proof']
                    assert r['valid'] and r['exit_code']==0 and q['oracle']=='PASS'
                    assert q['rows_per_file']==100_000_000 and q['rows_total']==200_000_000
                    assert q['file_sha256']==FILES and q['report_sha256']==REPORT
                    assert q==json.loads(z.read(f'trial-{t}-{m}.json'))==json.loads(z.read(r['log']).decode().splitlines()[-1])['worker_validation']
                    assert q['native_counts']['crc_calls']==201
                    if m=='rowfox':
                        assert q['native_counts']['match_native']==128 and q['native_counts']['match_probe_fallbacks']==0
                        assert q['native_counts']['mixed_calls']==128 and q['native_counts']['mixed_native']==128
                    assert q['thread_limits']=={'arrow_cpu':1,'arrow_io':1,'POLARS_MAX_THREADS':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1'}
                    assert q['end_to_end_seconds']>0 and q['peak_rss_bytes']>0 and q['temporary_ipc_bytes']>=0
                    data.append(dict(platform=os,block=b,trial=t,method=m,seconds=q['end_to_end_seconds'],process_seconds=r['elapsed_process_seconds'],rss_bytes=q['peak_rss_bytes'],temp_ipc_bytes=q['temporary_ipc_bytes'],report_sha256=q['report_sha256']))
        except (AssertionError,KeyError,OSError,ValueError,zipfile.BadZipFile) as exc:
            issues.append(f'{os} block {b}: failed or incomplete validation: {type(exc).__name__} {exc}')
    comparisons=[]
    for os in OSES:
        for rival in METHODS[1:]:
            ratios=[];raw=[]
            for b in range(1,13):
                by={(x['method'],x['trial']):x['seconds'] for x in data if x['platform']==os and x['block']==b}
                if any((m,t) not in by for t in (1,2) for m in METHODS):continue
                r=[by[(rival,t)]/by[('rowfox',t)] for t in (1,2)]
                ratios.append(st.median(r));raw.extend(r)
            lb=sorted(ratios)[1] if len(ratios)==12 else None
            comparisons.append(dict(platform=os,rival=rival,runner_blocks=len(ratios),per_runner_median_speedups=ratios,raw_paired_ratios=raw,paired_wins=sum(r>1 for r in raw),runner_median=st.median(ratios) if ratios else None,simultaneous_lower=lb,pass_gate=lb is not None and lb>1))
    passed=not issues and len(data)==288 and len(comparisons)==9 and all(r['pass_gate'] for r in comparisons)
    return dict(decision='PASS' if passed else 'BLOCK',runner_metadata=runner_metadata,attempts=len(data),expected_attempts=288,issues=issues,comparisons=comparisons,observations=data,one_sided_family_alpha=.05,independent_runner_blocks_required=12,lower_order_statistic=2)
if __name__=='__main__':
    cli=argparse.ArgumentParser();cli.add_argument('manifest',type=Path);cli.add_argument('--out',type=Path,required=True);args=cli.parse_args()
    result=audit(args.manifest.parent,json.loads(args.manifest.read_text()))
    args.out.write_text(json.dumps(result,indent=2)+'\n');print(result['decision'],result['attempts'],'/288');raise SystemExit(result['decision']!='PASS')
