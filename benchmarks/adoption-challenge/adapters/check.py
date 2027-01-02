"""Custom verdict CLI: 0=PASS, 1=FAIL, 2=INVALID, 3=unexpected error."""
import importlib
import json
import sys
from policy import Invalid, read

method, source, candidate = sys.argv[1:]
try:
    cols_a, a = read(source)
    cols_b, b = read(candidate)
    # Schema differences block delivery; a shared validator handles the input policy.
    if cols_a != cols_b:
        verdict = "FAIL"
    else:
        adapter = importlib.import_module(method.replace("-", "_") + "_adapter")
        verdict = "PASS" if adapter.equal(a, b) else "FAIL"
except Invalid:
    verdict = "INVALID"
except Exception as exc:
    print(json.dumps({"status":"ERROR", "error":type(exc).__name__ + ": " + str(exc)}))
    raise SystemExit(3)
print(json.dumps({"status":verdict}))
raise SystemExit({"PASS":0,"FAIL":1,"INVALID":2}[verdict])
