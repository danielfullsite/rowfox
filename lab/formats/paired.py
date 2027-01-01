from lab.formats.run import data, save
from rowfox.core import read_table, compare
import json, statistics, tempfile, time
from pathlib import Path
import oldcore

out = {}
with tempfile.TemporaryDirectory() as d:
    for ext in ("json", "xlsx"):
        a, b = [Path(d) / (s + "." + ext) for s in ("a", "b")]
        save(a, data(1))
        save(b, data(0))
        readers = {"release": oldcore.read_table, "checkout": read_table}
        timings = {k: [] for k in readers}
        for i in range(7):
            for name in list(readers)[:: (-1 if i % 2 else 1)]:
                f = readers[name]
                start = time.perf_counter()
                r = compare(f(a), f(b), "Date", [])
                elapsed = (time.perf_counter() - start) * 1000
                if not i and name == "release":
                    expected = r
                assert r == expected
                if i:
                    timings[name].append(round(elapsed, 3))
        out[ext] = timings
        print(ext, {k: statistics.median(v) for k, v in timings.items()}, flush=True)
Path("paired.json").write_text(json.dumps(out, indent=2) + "\n")
