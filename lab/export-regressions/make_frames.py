"""Write only synthetic input files to a new directory. Run the exporter separately."""
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
root.mkdir()
for fps in (23.98, 29.97, 59.94, 25, 30):
    folder = root / str(fps)
    folder.mkdir()
    data = {"video": {"fps": fps}, "schnitte": [3599.0],
            "szenen": [{"start": 0, "ende": 3599}, {"start": 3599, "ende": 3600}]}
    (folder / "anker.json").write_text(json.dumps(data), encoding="utf8")
