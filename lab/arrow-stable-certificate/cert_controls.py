"""Capture pre-benchmark environment, build and all controls without suppressing failures."""
import hashlib,json,os,platform,subprocess,sys,shutil
from pathlib import Path
root=Path(__file__).resolve().parent
out=root/'evidence';out.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(name,value):
    (out/name).write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
def command_output(args):
    try:return subprocess.check_output(args,stderr=subprocess.STDOUT,text=True,timeout=30).strip()
    except (OSError,subprocess.SubprocessError):return None
meta={'head':os.getenv('FROZEN_HEAD'),'checked_out_commit':command_output(['git','rev-parse','HEAD']),'run_id':os.getenv('GITHUB_RUN_ID'),'run_attempt':os.getenv('GITHUB_RUN_ATTEMPT'),'runner_os':os.getenv('RUNNER_OS'),'runner_arch':os.getenv('RUNNER_ARCH'),'runner_name':os.getenv('RUNNER_NAME'),'image_os':os.getenv('ImageOS'),'image_version':os.getenv('ImageVersion'),'platform':platform.platform(),'machine':platform.machine(),'processor':platform.processor(),'cpu_count':os.cpu_count(),'python':sys.version,'temp_free_bytes':shutil.disk_usage(os.getenv('RUNNER_TEMP') or root).free}
if sys.platform=='linux':
    meta['cpu_models']=sorted(set(line.split(':',1)[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines() if line.startswith('model name')))
elif sys.platform=='darwin':
    meta['cpu_model']=command_output(['sysctl','-n','machdep.cpu.brand_string'])
elif sys.platform=='win32':
    meta['cpu_model']=os.getenv('PROCESSOR_IDENTIFIER')
write('runner.json',meta)
status={'checks':[],'status':'RUNNING'}
def record(name,ok,detail=None):
    status['checks'].append({'name':name,'ok':ok,'detail':detail})
    write('controls.json',status);print(name,'PASS' if ok else 'FAIL',flush=True)
ok=meta['checked_out_commit']==meta['head'] and meta['run_attempt']=='1'
record('frozen checkout & first attempt',ok)
try:
    frozen={}
    for line in (root/'CERTIFICATE.sha256').read_text().splitlines():
        expected,name=line.split(maxsplit=1);name=name.strip()
        actual=sha(root/name)
        assert actual==expected,(name,actual,expected)
        frozen[name]=actual
    write('certificate-fingerprints.json',frozen)
    record('frozen certificate harness',True)
except Exception as exc:record('frozen certificate harness',False,str(exc))
commands=[('install',[sys.executable,'-m','pip','install','setuptools==80.9.0','numpy==2.3.5','pyarrow==25.0.1','polars==1.31.0','duckdb==1.3.2','pandas==2.2.3']),('build',[sys.executable,'setup_lab.py','build_ext','--inplace'])]+[(p,[sys.executable,p]) for p in ('test_crc.py','test_native_match.py','test_mixed_match.py','test_direct_arrow_v2.py','test_file_controls.py','test_opt_controls.py','test_mixed_engine.py')]
for name,args in commands:
    # Retain every attempted control, including failures. Subsequent controls are still run.
    with (out/(name+'.log')).open('w',encoding='utf-8') as log:
        p=subprocess.run(args,cwd=root,stdout=log,stderr=subprocess.STDOUT)
    record(name,p.returncode==0,p.returncode)
status['status']='PASS' if all(c['ok'] for c in status['checks']) else 'BLOCK'
write('controls.json',status)
raise SystemExit(status['status']!='PASS')
