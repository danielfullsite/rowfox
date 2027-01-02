"""Private, resource-limited child for experimental native CSV scale."""
import importlib.util
import resource
import sys

def main():
    # Do not increase limits inherited from the calling environment.
    for key, limit in ((resource.RLIMIT_AS,512*1024**2),(resource.RLIMIT_FSIZE,128*1024**2)):
        soft,hard=resource.getrlimit(key)
        target=min(limit,soft) if soft!=resource.RLIM_INFINITY else limit
        resource.setrlimit(key,(target,hard))
    spec=importlib.util.spec_from_file_location("_scale",sys.argv[1])
    if spec is None or spec.loader is None:return 2
    worker=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(worker)
    return worker.run_worker(sys.argv[2:])

if __name__=="__main__":
    raise SystemExit(main())
