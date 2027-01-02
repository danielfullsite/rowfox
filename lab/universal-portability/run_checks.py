import runpy,sys,platform
from pathlib import Path
from rowfox import core,_scan,_csvscan,_escapescan
root=Path(__file__).resolve().parent
assert Path(core.__file__).resolve().parent==root/"rowfox"
for module in (_scan,_csvscan,_escapescan):
    assert Path(module.__file__).resolve().parent==root/"rowfox",module
print(platform.platform(),sys.version,flush=True)
for name in ("duplicate_edge.py","universal_json_property.py","lazyjson_parity.py","lazyquoted_parity.py"):
    print("Running",name,flush=True);runpy.run_path(str(root/"checks"/name),run_name="__main__")
print("All isolated native/portable differential controls passed.",flush=True)
