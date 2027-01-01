"""Rowfox • Spreadsheet Olympics 01. Run from the repository root."""
import argparse, csv, hashlib, json, random, subprocess, tempfile
from decimal import Decimal
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "lab/data/seattle-weather.csv"
SYSTEM = "You audit CSV exports. Answer with exactly one word: PASS or FAIL."
TASK = ("Compare the export against the source by date. Row order does not matter. "
        "PASS only if the same dates have the same numeric values. Otherwise FAIL.")
HEADER = "date,temp_max\n"


def cases():
    with DATA.open() as f:
        data = [[r['date'], r['temp_max']] for r in csv.DictReader(f)]
    rng = random.Random(29)
    labels = ["clean"] * 12 + ["swap"] * 4 + ["edit"] * 4 + ["missing"] * 4
    rng.shuffle(labels)
    for i, label in enumerate(labels):
        src = data[60*i:60*i+4]
        out = [r[:] for r in src]
        a, b = rng.sample(range(4), 2)
        if label == "swap":
            while out[a][1] == out[b][1]:
                b = (b+1) % 4
            out[a][1], out[b][1] = out[b][1], out[a][1]
        elif label == "edit":
            out[a][1] = str(Decimal(out[a][1])+Decimal("0.1"))
        elif label == "missing":
            out.pop(a)
        rng.shuffle(out)
        expected = "PASS" if sorted(src) == sorted(out) else "FAIL"
        assert (label == "clean") == (expected == "PASS")
        yield dict(source=src, export=out, kind=label, expected=expected)


def table(rows):
    return HEADER + "".join(f"{k},{v}\n" for k, v in rows)


def prompt(c):
    return TASK + "\nSOURCE\n"+table(c["source"])+"EXPORT\n"+table(c["export"])+"Verdict?"


def parse(raw):
    answer = raw.strip().upper()
    return answer if answer in ("PASS", "FAIL") else "INVALID"


def reference(c):
    with tempfile.TemporaryDirectory() as d:
        for k in ("source", "export"):
            Path(d, k+".csv").write_text(table(c[k]))
        result = subprocess.run(["rowfox", "compare", "source.csv", "export.csv",
                                 "--key", "date", "--numeric", "temp_max"], cwd=d,
                                capture_output=True, text=True)
        assert result.returncode == int(c["expected"] == "FAIL"), result
        return result.stdout


def run(path, items):
    import llama_cpp
    model = llama_cpp.Llama(model_path=str(path), n_ctx=512, n_threads=4,
                            n_threads_batch=4, n_gpu_layers=0, seed=29,
                            chat_format="chatml", verbose=False)
    answers = []
    for i, c in enumerate(items):
        msg = [{"role":"system","content":SYSTEM}, {"role":"user","content":prompt(c)}]
        result = model.create_chat_completion(messages=msg, temperature=0, max_tokens=8)
        raw = result["choices"][0]["message"]["content"]
        answers.append(raw)
        print(i, repr(raw), flush=True)
    with path.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    return dict(sha256=digest, runtime=llama_cpp.__version__, answers=answers)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("weights", nargs="?", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    items = list(cases())
    if args.weights:
        result = run(args.weights, items)
    else:
        result = dict(system=SYSTEM, task=TASK, cases=items,
                      checks=[reference(c) for c in items])
    args.output.write_text(json.dumps(result, indent=2)+"\n")
