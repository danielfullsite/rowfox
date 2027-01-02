# Twenty — Rowfox pilot proposal
Public context: https://github.com/twentyhq/twenty/issues/34507
Signal: Recent reported invalid date normalization on CSV import. This is an issue or request, not proof of current customer need or willingness to pay.

## Proposed workflow
Use an independent strict calendar parser to create the approved accepted-record list, then compare the CRM re-export.
Before accepting an import; reconcile rejected input separately.
Inputs needed: An accepted-record list plus rejection log from independent validation, and the import result. Rowfox itself does not validate calendar dates.

## Local synthetic quick start
Install `rowfox==0.7.8` in an isolated Python environment. In this directory run:
```sh
python -m rowfox compare approved.csv faithful.csv --key id --json
python -m rowfox compare approved.csv fault.csv --key id --json
python -m rowfox compare approved.csv missing.csv --key id --json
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
id,day
d4,2024-02-29
d5,2026-04-30
d6,2026-12-31
```

### faithful.csv
```csv
id,day
d6,2026-12-31
d5,2026-04-30
d4,2024-02-29
```

### fault.csv
```csv
id,day
d4,2024-02-29
d5,2026-04-30
d6,2026-12-31
d1,2025-03-01
```

### input_dates.csv
```csv
id,day
d1,2025-02-29
d2,2026-04-31
d3,2026-02-30
d4,2024-02-29
d5,2026-04-30
d6,2026-12-31
```

### missing.csv
```csv
id,day
d4,2024-02-29
d5,2026-04-30
```

### rejected_dates.csv
```csv
id,day
d1,2025-02-29
d2,2026-04-31
d3,2026-02-30
```

## Observed evidence (Linux x86-64, Python 3.12, Rowfox 0.7.8)
Two local runs per case; six checks passed on the same host. Not a test of the upstream system.

### faithful.run1.json
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "fdbc65aab94f7739e6330bf7b559222cdb34e35d4f5a116c71bd20d47874fa0c",
  "candidate_sha256": "56770444ea0bf252247693328e23f802bf795560db47afcf943e364e9ac875c9",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### fault.run1.json
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "fdbc65aab94f7739e6330bf7b559222cdb34e35d4f5a116c71bd20d47874fa0c",
  "candidate_sha256": "cfeb1b136071e7b33f52b9fea44c5925f91a8f13012139d4edfe644cf141b1ee",
  "source_rows": 3,
  "candidate_rows": 4,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 1,
  "changed_rows": 0,
  "findings": [
    {
      "code": "ADDED_ROW",
      "row": "d1"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### missing.run1.json
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "fdbc65aab94f7739e6330bf7b559222cdb34e35d4f5a116c71bd20d47874fa0c",
  "candidate_sha256": "70f4278b8bc2308587bf509406d3014b3723b86079d4d539ddb8ed9bebba99a9",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "d6"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

Prepared with AI assistance. No production data, credentials, or external service calls were used.
