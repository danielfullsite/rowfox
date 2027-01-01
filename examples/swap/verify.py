"""Run from the repository root with python examples/swap/verify.py."""
import csv
import itertools
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    source = Path(__file__).with_name("source.csv")
    with source.open(newline="", encoding="utf-8") as f:
        truth = {row["id"]: row["amount"] for row in csv.DictReader(f)}
    if len(truth) != 3 or len(set(truth.values())) != 3:
        raise ValueError("Expected three IDs with three distinct amounts")
    accepted = rejected = 0
    with tempfile.TemporaryDirectory() as tmp:
        candidate = Path(tmp) / "candidate.csv"
        for amounts in itertools.permutations(truth.values()):
            assigned = dict(zip(truth, amounts))
            for order in itertools.permutations(truth):
                with candidate.open("w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow(["id", "amount"])
                    writer.writerows((key, assigned[key]) for key in order)
                result = subprocess.run(
                    [sys.executable, "-m", "rowfox", "compare", str(source),
                     str(candidate), "--key", "id", "--numeric", "amount"],
                    capture_output=True, text=True, check=False,
                )
                expected = int(assigned != truth)
                label = "Rowfox FAIL" if expected else "Rowfox PASS"
                if result.returncode != expected or label not in result.stdout:
                    raise RuntimeError((assigned, order, result))
                accepted += 1 - expected
                rejected += expected
    print(f"{accepted} valid exports accepted, {rejected} incorrect exports rejected.")


if __name__ == "__main__":
    main()
