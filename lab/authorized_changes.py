"""Authorized change / artifact delivery lab on the public Seattle weather table."""
import csv,copy,json,hashlib,tempfile
from pathlib import Path
from lab.real_world import SOURCE,KEY,NUM,write
from reportrift.core import read_table,compare,run_contract,make_receipt,replay_receipt,InvalidInput
from reportrift import __version__

def outcome():
    with tempfile.TemporaryDirectory() as temp:
        p=Path(temp);src=p/'data.csv';src.write_bytes(SOURCE.read_bytes())
        with src.open(newline='') as f:
            reader=csv.DictReader(f);source=list(reader);fields=reader.fieldnames
        sha=hashlib.sha256(src.read_bytes()).hexdigest()
        approved={"row":"2012-01-02","field":"precipitation","before":"10.9","after":"9.9"}
        changes=[approved]
        candidate=p/'edited.csv';metadata=p/'metadata.json';report=p/'report.md'
        manifest={"version":1,"checks":[
            {"id":"authorized-change","kind":"edit","source":"data.csv","source_sha256":sha,"candidate":"edited.csv","key":KEY,"numeric":NUM,"changes":changes},
            {"id":"metadata","kind":"json","candidate":"metadata.json","assertions":[{"pointer":"/rows","op":"equals","value":1461},{"pointer":"/review/status","op":"equals","value":"completed"},{"pointer":"/review/approved_edits","op":"equals","value":1}]},
            {"id":"summary","kind":"artifact","candidate":"report.md","rules":{"contains":["# Change summary","2012-01-02"],"not_contains":["TODO"],"min_bytes":30}},
        ]}
        contract=p/'contract.json';contract.write_text(json.dumps(manifest,indent=2)+'\n');pin=hashlib.sha256(contract.read_bytes()).hexdigest()
        controls=["correct","unchanged","unapproved_cell","missing_row","duplicate_row","wrong_metadata","incomplete_report"]
        observed=[]
        for case in controls:
            rows=copy.deepcopy(source)
            if case!="unchanged":rows[1]["precipitation"]="9.9"
            if case=="unapproved_cell":rows[2]["precipitation"]="1.8"
            if case=="missing_row":rows.pop()
            if case=="duplicate_row":rows.append(rows[-1].copy())
            write(candidate,rows,fields)
            metadata.write_text(json.dumps({"rows":1460 if case=="wrong_metadata" else 1461,"review":{"status":"completed","approved_edits":1}}))
            report.write_text("# Change summary\nUpdated observation for 2012-01-02.\n"+("TODO\n" if case=="incomplete_report" else "Reviewed.\n"))
            try:
                r=run_contract(contract,pin);status=r["status"];checks={c["id"]:c["result"]["status"] for c in r["checks"]}
            except InvalidInput as e: status="INVALID";checks={};r=None
            expected="PASS" if case=="correct" else "INVALID" if case=="duplicate_row" else "FAIL"
            assert status==expected,(case,status,expected)
            ordinary=compare(read_table(src),read_table(candidate),KEY,NUM)["status"] if case!="duplicate_row" else "INVALID"
            observed.append({"case":case,"expected":expected,"reviewed_delivery":status,"check_statuses":checks,"ordinary_equivalence_diff":ordinary})
            if case=="correct":
                receipt=p/'receipt.json';receipt.write_text(json.dumps(make_receipt(r)))
                assert replay_receipt(contract,receipt,pin)["receipt_reproduced"]
        try:replay_receipt(contract,receipt,pin);stale=False
        except InvalidInput:stale=True
        assert stale
        return {"engine":__version__,"rows":len(source),"source_sha256":sha,"scope":"Real historical dataset, authored hypothetical approved edit and other controls; no actual NOAA data modified or AI failure rate measured.","cases":observed,"replayed_pass_receipt":True,"stale_receipt_rejected":stale}
if __name__=="__main__":print(json.dumps(outcome(),indent=2))
