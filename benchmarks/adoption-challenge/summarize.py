"""Generate a compact audit ledger with hashes of the raw process output."""
import json
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
def summarize(results):
    def digest(s):
        return hashlib.sha256(s.encode()).hexdigest()
    def clean(entry):
        out = {k: v for k, v in entry.items() if k not in ("stdout", "stderr")}
        out["stdout_sha256"] = digest(entry["stdout"])
        out["stderr_sha256"] = digest(entry["stderr"])
        if not entry["ok"]:
            out["stdout"] = entry["stdout"].replace(str(ROOT), "<challenge>")
            out["stderr"] = entry["stderr"].replace(str(ROOT), "<challenge>")
        return out
    for method in results["methods"].values():
        if "cases" not in method:
            continue
        for key in ("first_decision_attempts", "cases"):
            method[key] = [clean(entry) for entry in method[key]]
    return results

if __name__ == "__main__":
    payload = summarize(json.loads((ROOT / "results.json").read_text()))
    (ROOT / "observations.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
