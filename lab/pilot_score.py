"""Score a blinded, paired pilot from anonymous local observations; no uploads."""
import csv
import json
import statistics
import sys
from decimal import Decimal
from pathlib import Path

HEADER = "team,batch,tool,case,expected,observed,first_seconds,change_seconds,own_data,automatic_repeat".split(",")
TEAMS = ("A", "B", "C", "D", "E")
TOOLS = ("rowfox", "pandas")


def template():
    yield HEADER
    for i,team in enumerate(TEAMS):
        for j,tool in enumerate(TOOLS[::1 if i%2==0 else -1]):
            for case in range(1,16):
                yield [team, str(j+1), tool, str(j*15+case), "", "", "", "", "", ""]


def score(rows):
    expected_keys = {tuple(r[:4]) for r in list(template())[1:]}
    seen=set()
    truth={}
    times={t:[] for t in TOOLS}
    errors={t:dict(unsafe=0,false_alarms=0,abandoned=0) for t in TOOLS}
    repeat=set()
    teams={}
    for row in rows:
        if len(row)!=len(HEADER) or tuple(row[:4]) not in expected_keys or tuple(row[:4]) in seen:
            raise ValueError("Unexpected or repeated assignment")
        seen.add(tuple(row[:4]))
        team,batch,tool,case,expected,actual,seconds,change,own,again=row
        if expected not in ("PASS","BLOCK") or actual not in ("PASS","BLOCK","ABANDON"):
            raise ValueError("Incomplete acceptance decisions")
        if truth.setdefault(case,expected)!=expected:
            raise ValueError("Contradictory case labels")
        if own not in ("0","1") or again not in ("0","1"):
            raise ValueError("Use 0/1 for own_data and automatic_repeat")
        if tool=="rowfox" and own==again=="1" and actual==expected:
            repeat.add(team)
        e=errors[tool]
        e["abandoned"]+=actual=="ABANDON"
        e["unsafe"]+=expected=="BLOCK" and actual=="PASS"
        e["false_alarms"]+=expected=="PASS" and actual=="BLOCK"
        if actual!="ABANDON":
            vals=[Decimal(v) for v in [seconds,change]]
            if not all(v.is_finite() and 0<v<=86400 for v in vals):
                raise ValueError("Invalid elapsed seconds")
            times[tool].append(vals)
            teams.setdefault(team,{}).setdefault(tool,[]).append(vals)
    if seen!=expected_keys or set(truth.values())!={"PASS","BLOCK"}:
        raise ValueError("Need five complete paired teams and both outcomes")
    def med(data):
        return [float(statistics.median(col)) for col in zip(*data)]
    summary={k:med(v) for k,v in times.items()}
    eligible=not any(e["abandoned"] for e in errors.values())
    win=(eligible and not errors["rowfox"]["unsafe"]
         and errors["rowfox"]["false_alarms"]<=errors["pandas"]["false_alarms"]
         and summary["rowfox"][0]<=0.7*summary["pandas"][0])
    return dict(threshold_met=win,errors=errors,median_first_and_change_seconds=summary,
                per_team={k:{t:med(v) for t,v in detail.items()} for k,detail in teams.items()},
                self_reported_repeat_teams=len(repeat))


if __name__=="__main__":
    if sys.argv[1:]==["--template"]:
        csv.writer(sys.stdout).writerows(template())
    else:
        with Path(sys.argv[1]).open(newline="",encoding="utf8") as f:
            reader=csv.reader(f)
            if next(reader)!=HEADER:
                raise SystemExit("Use --template to generate the input")
            print(json.dumps(score(reader),indent=2))
