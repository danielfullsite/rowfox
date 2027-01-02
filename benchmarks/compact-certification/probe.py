"""Isolated in-process startup/verification probe, no added runtime packages."""
import json, os, sys, time
if os.name != "nt":
    import ctypes
from pathlib import Path

def peak():
    if os.name != "nt":
        import resource
        v=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return int(v if sys.platform=="darwin" else v*1024)
    from ctypes import wintypes as w
    class PMC(ctypes.Structure):
        _fields_=[("cb",w.DWORD),("PageFaultCount",w.DWORD)]+[(n,ctypes.c_size_t) for n in ("PeakWorkingSetSize","WorkingSetSize","QuotaPeakPagedPoolUsage","QuotaPagedPoolUsage","QuotaPeakNonPagedPoolUsage","QuotaNonPagedPoolUsage","PagefileUsage","PeakPagefileUsage")]
    k=ctypes.WinDLL("kernel32",use_last_error=True)
    k.GetCurrentProcess.restype=w.HANDLE
    ps=ctypes.WinDLL("psapi",use_last_error=True)
    ps.GetProcessMemoryInfo.argtypes=[w.HANDLE,ctypes.POINTER(PMC),w.DWORD]
    p=PMC();p.cb=ctypes.sizeof(p)
    if not ps.GetProcessMemoryInfo(k.GetCurrentProcess(),ctypes.byref(p),p.cb):raise ctypes.WinError(ctypes.get_last_error())
    return p.PeakWorkingSetSize

def modules():
    if os.name!="nt":return []
    from ctypes import wintypes as w
    k=ctypes.WinDLL("kernel32",use_last_error=True);k.GetCurrentProcess.restype=w.HANDLE
    ps=ctypes.WinDLL("psapi",use_last_error=True)
    ps.EnumProcessModulesEx.argtypes=[w.HANDLE,ctypes.POINTER(w.HMODULE),w.DWORD,ctypes.POINTER(w.DWORD),w.DWORD]
    ps.GetModuleFileNameExW.argtypes=[w.HANDLE,w.HMODULE,w.LPWSTR,w.DWORD]
    ps.GetModuleFileNameExW.restype=w.DWORD
    h=k.GetCurrentProcess();arr=(w.HMODULE*2048)();needed=w.DWORD()
    if not ps.EnumProcessModulesEx(h,arr,ctypes.sizeof(arr),ctypes.byref(needed),3):raise ctypes.WinError(ctypes.get_last_error())
    if needed.value>ctypes.sizeof(arr):raise RuntimeError("module list truncated")
    result=[]
    for m in arr[:needed.value//ctypes.sizeof(w.HMODULE)]:
        buf=ctypes.create_unicode_buffer(32768)
        if not ps.GetModuleFileNameExW(h,m,buf,len(buf)):raise ctypes.WinError(ctypes.get_last_error())
        result.append(buf.value)
    return sorted(result,key=str.lower)

def main():
    method,adapter,left,right,repeats=sys.argv[1:]
    t=time.perf_counter_ns()
    if method=="deepdiff":
        sys.path.insert(0,adapter)
        from policy import read
        from deepdiff_adapter import equal
        def compare():
            ca,a=read(left);cb,b=read(right)
            return "PASS" if ca==cb and equal(a,b) else "FAIL"
    else:
        import rowfox.cli
        from rowfox.gate import gate
        def compare():
            d=gate(left,right,["store","invoice"],["amount"],engine="native")
            assert d["engine"]=="native"
            return d
    imp=time.perf_counter_ns()-t
    samples=[];results=[]
    for i in range(int(repeats)):
        t=time.perf_counter_ns();res=compare();samples.append(time.perf_counter_ns()-t);results.append(res)
    if os.name == "nt":
        print(json.dumps({"phase":"work_done","pid":os.getpid()}),flush=True)
        if sys.stdin.readline().strip()!="continue":raise RuntimeError("observer handshake failed")
        rss=None
    else:
        rss=peak()
    import importlib.metadata as md
    required={d.metadata["Name"]:d.requires or [] for d in md.distributions()}
    result={"import_ns":imp,"work_ns":samples,"results":results,"peak_rss_bytes":rss,"modules":modules() if os.name!="nt" else None,"metadata_requires":required,"base_prefix":sys.base_prefix,"prefix":sys.prefix,"python":sys.version}
    if os.name=="nt":
        print(json.dumps({"phase":"metadata_done","pid":os.getpid(),"result":result}),flush=True)
        if sys.stdin.readline().strip()!="continue":raise RuntimeError("observer handshake failed")
    else:print(json.dumps(result))
if __name__=="__main__":main()
