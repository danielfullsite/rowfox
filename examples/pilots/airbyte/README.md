# Airbyte — Rowfox pilot proposal
Public context: https://github.com/airbytehq/airbyte/issues/85372
Signal: Recent reported data loss in Shopify bulk sync. This is an issue or request, not proof of current customer need or willingness to pay.

## Proposed workflow
Compare an independently enumerated source manifest against the destination before accepting a completed ingestion; separately reconcile the checkpoint.
After each completed bulk sync; do not advance the business acceptance gate on missing IDs.
Inputs needed: An exported source snapshot at the same cutoff and a destination export; checkpoint correctness is outside this test.

## Local synthetic quick start
Install `rowfox==0.7.8` in an isolated Python environment. In this directory run:
```sh
python -m rowfox compare approved.csv faithful.csv --key id --numeric amount_minor --json
python -m rowfox compare approved.csv fault.csv --key id --numeric amount_minor --json
python -m rowfox compare approved.csv missing.csv --key id --numeric amount_minor --json
```
Expected faithful PASS, modeled fault FAIL, missing FAIL. A FAIL/INVALID result should hold the *acceptance decision*, not modify the upstream system. The fixture models a failure class; it does not reproduce the upstream implementation. Rowfox compares declared data and keys, not independently established source truth.

## Optional evaluation
- Pick one recurring workflow and an independent approved reference at the same cutoff.
- Run local checks on an isolated copy with authorized non-sensitive or appropriately sanitized data; share only redacted findings if desired.
- Record an actual decision (accept / hold / investigate), and run again on a new normal input without our prompting.
- If useful, the team may add the command to its own existing CI or scheduled export process after approval.
- Trial and initial integration guidance are free; discuss optional paid integration and support only if the team voluntarily identifies recurring value. No binding pricing, SLA, production access, or payment is assumed.


## Self-contained synthetic fixtures
Save these as the named CSV files in an isolated local directory before running the commands above.

### approved.csv
```csv
id,kind,amount_minor
s001,order,1500
s002,refund,-200
s003,order,900
```

### faithful.csv
```csv
id,kind,amount_minor
s003,order,900
s002,refund,-200
s001,order,1500
```

### fault.csv
```csv
id,kind,amount_minor
s001,order,1500
s003,order,900
```

### missing.csv
```csv
id,kind,amount_minor
s001,order,1500
s002,refund,-200
```

## Observed evidence (Linux x86-64, Python 3.12, Rowfox 0.7.8)
Two local runs per case; six checks passed on the same host. Not a test of the upstream system.

### faithful.run1.json
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "f7b2033717bbd66c89081fb87f52d5736b2e629c3d0ed276f712ac9b21db2ef2",
  "candidate_sha256": "72df8094b6b56827329ecf219ec493fc08b69d737adaaed131bca918346f07bc",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [],
  "totals": [
    {
      "field": "amount_minor",
      "source": "2200",
      "candidate": "2200",
      "equal": true
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### fault.run1.json
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "f7b2033717bbd66c89081fb87f52d5736b2e629c3d0ed276f712ac9b21db2ef2",
  "candidate_sha256": "8006d4dd09f0da3cd8226224a1a400142d14159f1ca7b5a1382dc4ecd6b9e498",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "s002"
    }
  ],
  "totals": [
    {
      "field": "amount_minor",
      "source": "2200",
      "candidate": "2400",
      "equal": false
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### missing.run1.json
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "f7b2033717bbd66c89081fb87f52d5736b2e629c3d0ed276f712ac9b21db2ef2",
  "candidate_sha256": "f08096258e6238fbe131d36cb499b8113c87e54d56942a9463cda582b5c8733f",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "s003"
    }
  ],
  "totals": [
    {
      "field": "amount_minor",
      "source": "2200",
      "candidate": "1300",
      "equal": false
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

Prepared with AI assistance. No production data, credentials, or external service calls were used.
