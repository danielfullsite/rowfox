# Expensify — Rowfox pilot proposal
Public context: https://github.com/Expensify/App/issues/108959
Signal: Recent reported duplicate accounting exports. This is an issue or request, not proof of current customer need or willingness to pay.

## Proposed workflow
Compare the approved expense-line manifest with a staging export; reject duplicate stable posting identities.
Before approving each accounting export; never trigger payment.
Inputs needed: An independently approved export manifest and a staged accounting extract, no real expense data or QuickBooks access.

## Local synthetic quick start
Install `rowfox==0.7.8` in an isolated Python environment. In this directory run:
```sh
python -m rowfox compare approved.csv faithful.csv --key expense_line_id --numeric amount_minor --json
python -m rowfox compare approved.csv fault.csv --key expense_line_id --numeric amount_minor --json
python -m rowfox compare approved.csv missing.csv --key expense_line_id --numeric amount_minor --json
```
Expected faithful PASS, modeled fault INVALID, missing FAIL. A FAIL/INVALID result should hold the *acceptance decision*, not modify the upstream system. The fixture models a failure class; it does not reproduce the upstream implementation. Rowfox compares declared data and keys, not independently established source truth.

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
expense_line_id,account,amount_minor
e01,travel,3750
e02,meals,1250
e03,supplies,1000
```

### faithful.csv
```csv
expense_line_id,account,amount_minor
e03,supplies,1000
e02,meals,1250
e01,travel,3750
```

### fault.csv
```csv
expense_line_id,account,amount_minor
e01,travel,3750
e02,meals,1250
e03,supplies,1000
e01,travel,3750
```

### missing.csv
```csv
expense_line_id,account,amount_minor
e01,travel,3750
e02,meals,1250
```

## Observed evidence (Linux x86-64, Python 3.12, Rowfox 0.7.8)
Two local runs per case; six checks passed on the same host. Not a test of the upstream system.

### faithful.run1.json
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "067597506c54c48d1d5316f26deb2888be91fb4524c2091097e1e31364646c88",
  "candidate_sha256": "64647ec8952d8642da05b9a5d62c64db4377d51012727bd726d89e746d91e235",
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
      "source": "6000",
      "candidate": "6000",
      "equal": true
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### fault.run1.json
```json
{"schema": "reportrift.error.v1", "status": "INVALID", "error": "Duplicate row key; choose a unique identifier."}
```

### missing.run1.json
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "067597506c54c48d1d5316f26deb2888be91fb4524c2091097e1e31364646c88",
  "candidate_sha256": "f4efebde2049ad9efb0c566fb764f0a0a8f2d69d43bd21649d2d48bbaabe7b46",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "e03"
    }
  ],
  "totals": [
    {
      "field": "amount_minor",
      "source": "6000",
      "candidate": "5000",
      "equal": false
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

Prepared with AI assistance. No production data, credentials, or external service calls were used.
