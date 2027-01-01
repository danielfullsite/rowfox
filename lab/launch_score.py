"""Analyze manually observed GitHub counts. Offline and read-only."""
import csv
import json
import sys
from datetime import datetime, timedelta

TARGET = 100000


def score(stream):
    data=csv.DictReader(stream)
    if data.fieldnames!=["observed_utc","stars"]:
        raise ValueError("Expected observed_utc,stars")
    first=last=None
    snapshots=[]
    for row in data:
        at=datetime.fromisoformat(row["observed_utc"].replace("Z","+00:00"))
        count=int(row["stars"])
        if at.tzinfo is None or at.utcoffset()!=timedelta(0) or count<0 or (last and at<=last):
            raise ValueError("Use increasing UTC times and nonnegative counts")
        if first is None:
            first=at
            base=count
        last=at
        elapsed=(at-first).total_seconds()/3600
        if elapsed>24:
            raise ValueError("Do not extend the launch window")
        net=count-base
        snapshots.append(dict(hour=elapsed,net=net,linear_target=round(TARGET*elapsed/24),
                              needed_per_hour=round(max(0,TARGET-net)/(24-elapsed),2) if elapsed<24 else None))
    if first is None:
        raise ValueError("No observations")
    return dict(close_utc=(first+timedelta(hours=24)).isoformat(),
                goal_met=net>=TARGET if elapsed==24 else None,observations=snapshots)


if __name__=="__main__":
    with open(sys.argv[1],newline="",encoding="utf8") as src:
        print(json.dumps(score(src),indent=2))
