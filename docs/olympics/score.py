"""Score the stored run or a new run. No dependencies for offline scoring."""
import json
import sys
from pathlib import Path
from run import cases, parse, SYSTEM, TASK

data = json.loads(Path(__file__).with_name("results.json").read_text())
items = list(cases())
assert items == data["cases"] and data["system"] == SYSTEM and data["task"] == TASK
assert len(items) == 24 and sum(c["expected"] == "PASS" for c in items) == 12
models = data["models"] if len(sys.argv) == 1 else [json.loads(Path(sys.argv[1]).read_text())]
for m in models:
    answers = list(map(parse, m["answers"]))
    assert len(answers) == 24
    good, bad = [sum(a == c["expected"] == label for a,c in zip(answers, items))
                 for label in ("PASS", "FAIL")]
    print(m.get("name", "Submission"), good+bad, "/24 | valid accepted", good,
          "| errors caught", bad, "| invalid outputs", answers.count("INVALID"))
