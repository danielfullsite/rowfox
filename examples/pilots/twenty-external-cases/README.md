# Rowfox: external data acceptance examples

Twenty synthetic examples. These model reported failure classes, not upstream fixes or production evidence. All 120 expected local checks passed on one Linux host, using Rowfox 0.7.8. Each section is self-contained: copy the CSV fixtures into a new local folder and execute the commands there.

[activepieces](#activepieces) | [akretion](#akretion) | [beekeeper](#beekeeper) | [budibase](#budibase) | [datumesh](#datumesh) | [dbeaver](#dbeaver) | [everyapp](#everyapp) | [ghost](#ghost) | [grash](#grash) | [grist](#grist) | [invoiceninja](#invoiceninja) | [mainspring](#mainspring) | [medusa](#medusa) | [metabase](#metabase) | [prestashop](#prestashop) | [reloop](#reloop) | [signoz](#signoz) | [superset](#superset) | [wealthfolio](#wealthfolio) | [ydb](#ydb)

---

## activepieces
Public issue: https://github.com/activepieces/activepieces/issues/16343

Reconcile approved post-edit state against export by stable IDs to flag wrong-row writes.

**Reference contract:** No actions against service, no failed deletion simulation; read-only synthetic comparison.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key record_id --json
python -m rowfox compare approved.csv fault.csv --key record_id --json
python -m rowfox compare approved.csv missing.csv --key record_id --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
record_id,label
r1,Alpha
r2,Updated Beta
r3,Gamma
```

### faithful.csv
```csv
record_id,label
r3,Gamma
r2,Updated Beta
r1,Alpha
```

### fault.csv
```csv
record_id,label
r1,Updated Beta
r2,Beta
r3,Gamma
```

### missing.csv
```csv
record_id,label
r1,Alpha
r2,Updated Beta
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "59993e554cf3cd04f2adc959c446397b73899bf9755f7835b1634d29b3ec77b4",
  "candidate_sha256": "acae9d52344d4a4cbcf7bb57d4891c4eb94cdd82548301670fe64954647a6fc3",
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

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "59993e554cf3cd04f2adc959c446397b73899bf9755f7835b1634d29b3ec77b4",
  "candidate_sha256": "23f69528a081a752d451dfc41f26c87d3831858401eaae626ea88fd7173e2f8e",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 2,
  "findings": [
    {
      "code": "CHANGED_CELL",
      "row": "r1",
      "field": "label",
      "expected": "Alpha",
      "actual": "Updated Beta"
    },
    {
      "code": "CHANGED_CELL",
      "row": "r2",
      "field": "label",
      "expected": "Updated Beta",
      "actual": "Beta"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "59993e554cf3cd04f2adc959c446397b73899bf9755f7835b1634d29b3ec77b4",
  "candidate_sha256": "7b6a2892c3894e61b940d29c8c6b54e3c734574952b71a729233772ccb8693c1",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "r3"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

---

## akretion
Public issue: https://github.com/akretion/odoo-usability/issues/264

Reconcile approved retrospective outstanding lines, including offsetting extra items that leave net totals unchanged.

**Reference contract:** Accounting cutoff rules must be approved by accountant; no financial records or advice.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key journal_line_id --numeric outstanding_minor --json
python -m rowfox compare approved.csv fault.csv --key journal_line_id --numeric outstanding_minor --json
python -m rowfox compare approved.csv missing.csv --key journal_line_id --numeric outstanding_minor --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
journal_line_id,outstanding_minor
j1,2000
j2,1000
j3,-500
```

### faithful.csv
```csv
journal_line_id,outstanding_minor
j3,-500
j2,1000
j1,2000
```

### fault.csv
```csv
journal_line_id,outstanding_minor
j1,2000
j2,1000
j3,-500
paired-a,1000
paired-b,-1000
```

### missing.csv
```csv
journal_line_id,outstanding_minor
j1,2000
j2,1000
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "933786c9ff66ea5382254a32755e4b18f2de1a197532f747a799565a69e76b92",
  "candidate_sha256": "164391497e72dc64fcb6741197b5f03f63d9b2a23654a3140d08eaf4b42b5ffe",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [],
  "totals": [
    {
      "field": "outstanding_minor",
      "source": "2500",
      "candidate": "2500",
      "equal": true
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "933786c9ff66ea5382254a32755e4b18f2de1a197532f747a799565a69e76b92",
  "candidate_sha256": "b4444a79ba62e2a942ea889b98805559d9c92e1022e24c06285d45e72b474d06",
  "source_rows": 3,
  "candidate_rows": 5,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 2,
  "changed_rows": 0,
  "findings": [
    {
      "code": "ADDED_ROW",
      "row": "paired-a"
    },
    {
      "code": "ADDED_ROW",
      "row": "paired-b"
    }
  ],
  "totals": [
    {
      "field": "outstanding_minor",
      "source": "2500",
      "candidate": "2500",
      "equal": true
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "933786c9ff66ea5382254a32755e4b18f2de1a197532f747a799565a69e76b92",
  "candidate_sha256": "8044867d61e17932b73d0b12e828967bc69101ce8fed1b3843baa6028baf1286",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "j3"
    }
  ],
  "totals": [
    {
      "field": "outstanding_minor",
      "source": "2500",
      "candidate": "3000",
      "equal": false
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

---

## beekeeper
Public issue: https://github.com/beekeeper-studio/beekeeper-studio/issues/5285

Compare canonical Unicode source with destination records after import.

**Reference contract:** Decode original data independently using correct encoding before Rowfox; no live database.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key record_id --json
python -m rowfox compare approved.csv fault.csv --key record_id --json
python -m rowfox compare approved.csv missing.csv --key record_id --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
record_id,city
01,Málaga
02,Québec
03,Zürich
```

### faithful.csv
```csv
record_id,city
03,Zürich
02,Québec
01,Málaga
```

### fault.csv
```csv
record_id,city
01,M�laga
02,Québec
03,Zürich
```

### missing.csv
```csv
record_id,city
01,Málaga
02,Québec
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "bdfb399ff964d0ea0a975deb60c6e63555012383d86e0c2de32d4efeb152c77d",
  "candidate_sha256": "0bba85a674d257c390e43cb794c787666476540eaacae3628bded7589d2d157e",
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

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "bdfb399ff964d0ea0a975deb60c6e63555012383d86e0c2de32d4efeb152c77d",
  "candidate_sha256": "e79bb22a71721bf48706915dbc1f3f8dd19542cc7a36608d7e3e937da7c5d0d0",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 1,
  "findings": [
    {
      "code": "CHANGED_CELL",
      "row": "01",
      "field": "city",
      "expected": "Málaga",
      "actual": "M�laga"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "bdfb399ff964d0ea0a975deb60c6e63555012383d86e0c2de32d4efeb152c77d",
  "candidate_sha256": "4d5c9eab74022e4c654db10a907f1a1a943a2c0ce9952b4d15e88961a6c5d6f3",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "03"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

---

## budibase
Public issue: https://github.com/Budibase/budibase/issues/20370

Compare independently projected partial update with full post-import table to protect untouched fields.

**Reference contract:** Approved projection merges existing fields with intended update; no live table changes.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key job_id --numeric hours --json
python -m rowfox compare approved.csv fault.csv --key job_id --numeric hours --json
python -m rowfox compare approved.csv missing.csv --key job_id --numeric hours --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
job_id,title,hours,note
j1,Inspection,5,retain-A
j2,Repair,3,retain-B
j3,Service,7,retain-C
```

### faithful.csv
```csv
job_id,title,hours,note
j3,Service,7,retain-C
j2,Repair,3,retain-B
j1,Inspection,5,retain-A
```

### fault.csv
```csv
job_id,title,hours,note
j1,Inspection,5,
j2,Repair,3,
j3,Service,7,retain-C
```

### missing.csv
```csv
job_id,title,hours,note
j1,Inspection,5,retain-A
j2,Repair,3,retain-B
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "e078ce91200f9fdd7606c474bd7090db974bff4f6ba69ba7fef320135d80271a",
  "candidate_sha256": "b9873a68e43f53e51dd8e3dcc5badbac16ac399002ec50c76f1d510c8d9cbb42",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [],
  "totals": [
    {
      "field": "hours",
      "source": "15",
      "candidate": "15",
      "equal": true
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "e078ce91200f9fdd7606c474bd7090db974bff4f6ba69ba7fef320135d80271a",
  "candidate_sha256": "3046eb84fe63c77b0bdf98132b9da136fb6e9d7e979a4049ccb229591f2817f0",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 2,
  "findings": [
    {
      "code": "CHANGED_CELL",
      "row": "j1",
      "field": "note",
      "expected": "retain-A",
      "actual": ""
    },
    {
      "code": "CHANGED_CELL",
      "row": "j2",
      "field": "note",
      "expected": "retain-B",
      "actual": ""
    }
  ],
  "totals": [
    {
      "field": "hours",
      "source": "15",
      "candidate": "15",
      "equal": true
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "e078ce91200f9fdd7606c474bd7090db974bff4f6ba69ba7fef320135d80271a",
  "candidate_sha256": "c07ed461e09e4607abf13d51a2f5f58e03455f28d5596984922ddaf6ca9a0171",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "j3"
    }
  ],
  "totals": [
    {
      "field": "hours",
      "source": "15",
      "candidate": "8",
      "equal": false
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

---

## datumesh
Public issue: https://github.com/datumesh-com/datumesh-local/issues/2

Check approved manifest against signed-cell import projection before accepting completion.

**Reference contract:** Does not check signatures or actual loader.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key document_id --json
python -m rowfox compare approved.csv fault.csv --key document_id --json
python -m rowfox compare approved.csv missing.csv --key document_id --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
document_id,description
d1,"5"" cash box"
d2,second
d3,third
```

### faithful.csv
```csv
document_id,description
d3,third
d2,second
d1,"5"" cash box"
```

### fault.csv
```csv
document_id,description
d1,"5"" cash box"
```

### missing.csv
```csv
document_id,description
d1,"5"" cash box"
d2,second
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "501bc17795e6d31d46211d9f1f59afb5d125ba152981b2f272d8ccf169a06983",
  "candidate_sha256": "094b2d6aecc708b004d7a161845554cc068556d30bcadd76f46707d1a6c209bd",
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

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "501bc17795e6d31d46211d9f1f59afb5d125ba152981b2f272d8ccf169a06983",
  "candidate_sha256": "f0d81efa804a11c9d6d1a0fdd90e246dc34ab934ee592a27ee4ba65427abcdfc",
  "source_rows": 3,
  "candidate_rows": 1,
  "matched_rows": 1,
  "missing_rows": 2,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "d2"
    },
    {
      "code": "MISSING_ROW",
      "row": "d3"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "501bc17795e6d31d46211d9f1f59afb5d125ba152981b2f272d8ccf169a06983",
  "candidate_sha256": "701e283443c91a373fa0d94a4b68d8c1a0c081dba4141aa60f5d0ff63cc0c9be",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "d3"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

---

## dbeaver
Public issue: https://github.com/dbeaver/dbeaver/issues/20644

Reconcile a source-query snapshot against a decoded export before importing elsewhere.

**Reference contract:** CSV decoding and escape dialect must be agreed first; this tests decoded values, not the DBeaver exporter.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key item_id --json
python -m rowfox compare approved.csv fault.csv --key item_id --json
python -m rowfox compare approved.csv missing.csv --key item_id --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
item_id,name,color
a,Apple\,red
b,"Pe\""ar",green
c,"Pea
ch",orange
```

### faithful.csv
```csv
item_id,name,color
c,"Pea
ch",orange
b,"Pe\""ar",green
a,Apple\,red
```

### fault.csv
```csv
item_id,name,color
a,Apple,red
b,"Pe""ar",green
c,"Pea
ch",orange
```

### missing.csv
```csv
item_id,name,color
a,Apple\,red
b,"Pe\""ar",green
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "479124ce7bb46d5ca4ab3c487286e8604253ba04a0b023d73076844f67504c3e",
  "candidate_sha256": "373a1dd9948cd21b518dff34ce220a2687a0a3786f5172022011935b85a9634d",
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

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "479124ce7bb46d5ca4ab3c487286e8604253ba04a0b023d73076844f67504c3e",
  "candidate_sha256": "55975e2e6c0b3f253ba8d4a4bfd957777cc64bf7cc49641d601edd67df6d1aeb",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 2,
  "findings": [
    {
      "code": "CHANGED_CELL",
      "row": "a",
      "field": "name",
      "expected": "Apple\\",
      "actual": "Apple"
    },
    {
      "code": "CHANGED_CELL",
      "row": "b",
      "field": "name",
      "expected": "Pe\\\"ar",
      "actual": "Pe\"ar"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "479124ce7bb46d5ca4ab3c487286e8604253ba04a0b023d73076844f67504c3e",
  "candidate_sha256": "4766d15c355c458eec43e4adb823ba98f78e6c6c654e70a0c031eba650d45680",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "c"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

---

## everyapp
Public issue: https://github.com/every-app/open-crm/issues/3

Reconcile approved pipeline amounts after import; prevent false pipeline forecasts.

**Reference contract:** Independent locale/suffix normalization in minor units; do not claim upstream reproduction.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key deal_id --numeric amount_minor --json
python -m rowfox compare approved.csv fault.csv --key deal_id --numeric amount_minor --json
python -m rowfox compare approved.csv missing.csv --key deal_id --numeric amount_minor --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
deal_id,currency,amount_minor
d1,EUR,123456
d2,USD,5000000
d3,USD,120000000
```

### faithful.csv
```csv
deal_id,currency,amount_minor
d3,USD,120000000
d2,USD,5000000
d1,EUR,123456
```

### fault.csv
```csv
deal_id,currency,amount_minor
d1,EUR,123
d2,USD,5000
d3,USD,120
```

### missing.csv
```csv
deal_id,currency,amount_minor
d1,EUR,123456
d2,USD,5000000
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "d31d49bfb5cad695a9b76da033d165131ffde99e6dca0fc6cdc9cf8fbc7717a0",
  "candidate_sha256": "5624c03eb1666ad367d0e8bccc8a14aa9f661719c92ebf3e0a08aa409e4df029",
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
      "source": "125123456",
      "candidate": "125123456",
      "equal": true
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "d31d49bfb5cad695a9b76da033d165131ffde99e6dca0fc6cdc9cf8fbc7717a0",
  "candidate_sha256": "4bb27df946444daa04618c55b96edaacbd0ef434bbd1148ee3071dc24dcf9c5a",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 3,
  "findings": [
    {
      "code": "CHANGED_CELL",
      "row": "d1",
      "field": "amount_minor",
      "expected": "123456",
      "actual": "123"
    },
    {
      "code": "CHANGED_CELL",
      "row": "d2",
      "field": "amount_minor",
      "expected": "5000000",
      "actual": "5000"
    },
    {
      "code": "CHANGED_CELL",
      "row": "d3",
      "field": "amount_minor",
      "expected": "120000000",
      "actual": "120"
    }
  ],
  "totals": [
    {
      "field": "amount_minor",
      "source": "125123456",
      "candidate": "5243",
      "equal": false
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "d31d49bfb5cad695a9b76da033d165131ffde99e6dca0fc6cdc9cf8fbc7717a0",
  "candidate_sha256": "456722d8118db01304e2531193a2a33887e4ec13ce6d70ce1760a93a9bc7bb56",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "d3"
    }
  ],
  "totals": [
    {
      "field": "amount_minor",
      "source": "125123456",
      "candidate": "5123456",
      "equal": false
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

---

## ghost
Public issue: https://github.com/TryGhost/Ghost/issues/34357

Compare approved member IDs with successfully imported members.

**Reference contract:** No personal emails or production member list; not a parser reproduction.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key member_id --json
python -m rowfox compare approved.csv fault.csv --key member_id --json
python -m rowfox compare approved.csv missing.csv --key member_id --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
member_id,label
m1,alpha
m2,"quote "" inside"
m3,omega
```

### faithful.csv
```csv
member_id,label
m3,omega
m2,"quote "" inside"
m1,alpha
```

### fault.csv
```csv
member_id,label
m1,alpha
```

### missing.csv
```csv
member_id,label
m1,alpha
m2,"quote "" inside"
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "69d0140d44fbebd001dbcab5131d9efeccd18dc393c209b0aa992e5bd077738d",
  "candidate_sha256": "8af242501d0f3b8dc2b9e4f1fd4dff691bb81ae1de4768cd62e1fd002f7ed6ec",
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

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "69d0140d44fbebd001dbcab5131d9efeccd18dc393c209b0aa992e5bd077738d",
  "candidate_sha256": "74d8ac3d2722e8541d989621f7f58637e50afe0be2a1a6326d05e339bf219e70",
  "source_rows": 3,
  "candidate_rows": 1,
  "matched_rows": 1,
  "missing_rows": 2,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "m2"
    },
    {
      "code": "MISSING_ROW",
      "row": "m3"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "69d0140d44fbebd001dbcab5131d9efeccd18dc393c209b0aa992e5bd077738d",
  "candidate_sha256": "d2818c3b0859b0a5eca5352984dd1b2dc9d6f9e2a29a24cb55e46347db18d540",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "m3"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

---

## grash
Public issue: https://github.com/Grashjs/cmms/issues/398

Compare a locale-normalized asset register against imported values before maintenance planning.

**Reference contract:** Locale rules must be independently approved; no SheetJS invocation.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key asset_id --numeric cost_minor --json
python -m rowfox compare approved.csv fault.csv --key asset_id --numeric cost_minor --json
python -m rowfox compare approved.csv missing.csv --key asset_id --numeric cost_minor --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
asset_id,barcode,cost_minor,due_iso
a1,0012345,1250,2024-02-03
a2,000789,123450,2024-02-05
a3,00001,1000,2024-03-01
```

### faithful.csv
```csv
asset_id,barcode,cost_minor,due_iso
a3,00001,1000,2024-03-01
a2,000789,123450,2024-02-05
a1,0012345,1250,2024-02-03
```

### fault.csv
```csv
asset_id,barcode,cost_minor,due_iso
a1,12345,12500,2024-03-02
a2,789,123,2024-02-05
a3,00001,1000,2024-03-01
```

### missing.csv
```csv
asset_id,barcode,cost_minor,due_iso
a1,0012345,1250,2024-02-03
a2,000789,123450,2024-02-05
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "aee21567eed731b05b88a3a2ff8c0cbf3f8e139e90a35eb3ecf8d7279fa7089f",
  "candidate_sha256": "32b7d99697a2665ade14e419df80fdede23a750c24ed71bd1eb563ced29b7bc4",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [],
  "totals": [
    {
      "field": "cost_minor",
      "source": "125700",
      "candidate": "125700",
      "equal": true
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "aee21567eed731b05b88a3a2ff8c0cbf3f8e139e90a35eb3ecf8d7279fa7089f",
  "candidate_sha256": "b7feb56ccd565146876fef22f179ed3e1d633cf092979d363e54a9fbc8e0a7ec",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 2,
  "findings": [
    {
      "code": "CHANGED_CELL",
      "row": "a1",
      "field": "barcode",
      "expected": "0012345",
      "actual": "12345"
    },
    {
      "code": "CHANGED_CELL",
      "row": "a1",
      "field": "cost_minor",
      "expected": "1250",
      "actual": "12500"
    },
    {
      "code": "CHANGED_CELL",
      "row": "a1",
      "field": "due_iso",
      "expected": "2024-02-03",
      "actual": "2024-03-02"
    },
    {
      "code": "CHANGED_CELL",
      "row": "a2",
      "field": "barcode",
      "expected": "000789",
      "actual": "789"
    },
    {
      "code": "CHANGED_CELL",
      "row": "a2",
      "field": "cost_minor",
      "expected": "123450",
      "actual": "123"
    }
  ],
  "totals": [
    {
      "field": "cost_minor",
      "source": "125700",
      "candidate": "13623",
      "equal": false
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "aee21567eed731b05b88a3a2ff8c0cbf3f8e139e90a35eb3ecf8d7279fa7089f",
  "candidate_sha256": "3ede995a6b596fde2b30098d212428db04e1d1d6c47a843f31220a51863cf817",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "a3"
    }
  ],
  "totals": [
    {
      "field": "cost_minor",
      "source": "125700",
      "candidate": "124700",
      "equal": false
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

---

## grist
Public issue: https://github.com/gristlabs/grist-core/issues/2895

Compare authorized visible-view snapshot with exported file before delivering report.

**Reference contract:** Reference must reflect intended filter state, not entire source table.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key row_id --json
python -m rowfox compare approved.csv fault.csv --key row_id --json
python -m rowfox compare approved.csv missing.csv --key row_id --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
row_id,category
g1,A
g2,B
g3,A
```

### faithful.csv
```csv
row_id,category
g3,A
g2,B
g1,A
```

### fault.csv
```csv
row_id,category
g1,A
g3,A
```

### missing.csv
```csv
row_id,category
g1,A
g2,B
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "ea70d0deda01f1b98032b7dd8692d1e8c2da813df2508a374f1b70a70d55fd8a",
  "candidate_sha256": "789239f27bdaeba43ce1f090b0e587a0a2cdbb28b3c519f3a0bbbb4a626897c8",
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

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "ea70d0deda01f1b98032b7dd8692d1e8c2da813df2508a374f1b70a70d55fd8a",
  "candidate_sha256": "9f420a8f23f2f1de1d67a0daabfcfee6c6dc98fab11524721d684c097c7289f2",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "g2"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "ea70d0deda01f1b98032b7dd8692d1e8c2da813df2508a374f1b70a70d55fd8a",
  "candidate_sha256": "ee6aaacf31359a07ca00e7a0c8f4e4bf5d4a0d6f675c2a4e29ab945ef871b199",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "g3"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

---

## invoiceninja
Public issue: https://github.com/invoiceninja/invoiceninja/issues/13594

Compare independently approved line-level net amounts with staged e-invoice projection; identical invoice totals can conceal differences.

**Reference contract:** Illustrative arithmetic only; use authorized independent invoice oracle, not Peppol compliance certification.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key invoice_id --key line_id --numeric net_minor --json
python -m rowfox compare approved.csv fault.csv --key invoice_id --key line_id --numeric net_minor --json
python -m rowfox compare approved.csv missing.csv --key invoice_id --key line_id --numeric net_minor --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
invoice_id,line_id,net_minor
i1,1,900
i1,2,1500
i2,1,1000
```

### faithful.csv
```csv
invoice_id,line_id,net_minor
i2,1,1000
i1,2,1500
i1,1,900
```

### fault.csv
```csv
invoice_id,line_id,net_minor
i1,1,1000
i1,2,1400
i2,1,1000
```

### missing.csv
```csv
invoice_id,line_id,net_minor
i1,1,900
i1,2,1500
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "0899449038a24368b299de8de4d71daa3e0d5e83769bdd4d5e78f8a9df77c214",
  "candidate_sha256": "cbfa021e5a31bbc63047007657f8bda3b3df6aa765ef1279f3d5db33c8d55544",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [],
  "totals": [
    {
      "field": "net_minor",
      "source": "3400",
      "candidate": "3400",
      "equal": true
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification.",
  "key_columns": [
    "invoice_id",
    "line_id"
  ]
}
```

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "0899449038a24368b299de8de4d71daa3e0d5e83769bdd4d5e78f8a9df77c214",
  "candidate_sha256": "ba7e9cd2bb6b3aa2d9bfe6d0bc5c656f9732443bce4af83cf26b976705b8fd93",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 2,
  "findings": [
    {
      "code": "CHANGED_CELL",
      "row": [
        "i1",
        "1"
      ],
      "field": "net_minor",
      "expected": "900",
      "actual": "1000"
    },
    {
      "code": "CHANGED_CELL",
      "row": [
        "i1",
        "2"
      ],
      "field": "net_minor",
      "expected": "1500",
      "actual": "1400"
    }
  ],
  "totals": [
    {
      "field": "net_minor",
      "source": "3400",
      "candidate": "3400",
      "equal": true
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification.",
  "key_columns": [
    "invoice_id",
    "line_id"
  ]
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "0899449038a24368b299de8de4d71daa3e0d5e83769bdd4d5e78f8a9df77c214",
  "candidate_sha256": "168eaf33a0d5d14735cbf41bcdd1b0b7426996fc206ea27bcaa6e403556049bb",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": [
        "i2",
        "1"
      ]
    }
  ],
  "totals": [
    {
      "field": "net_minor",
      "source": "3400",
      "candidate": "2400",
      "equal": false
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification.",
  "key_columns": [
    "invoice_id",
    "line_id"
  ]
}
```

---

## mainspring
Public issue: https://github.com/MainspringEnergy/tap-quickbase-json/issues/6

Reconcile approved same-cutoff work order IDs after nightly ingestion.

**Reference contract:** Stable source snapshot required; no Quickbase access or concurrent pagination test.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key work_order_id --json
python -m rowfox compare approved.csv fault.csv --key work_order_id --json
python -m rowfox compare approved.csv missing.csv --key work_order_id --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
work_order_id,state
w01,closed
w02,assigned
w03,planned
```

### faithful.csv
```csv
work_order_id,state
w03,planned
w02,assigned
w01,closed
```

### fault.csv
```csv
work_order_id,state
w01,closed
w02,assigned
```

### missing.csv
```csv
work_order_id,state
w01,closed
w02,assigned
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "bab44559a15fdcca0a319e79a4efa7258121eebb6fafefb69219386c130a7a26",
  "candidate_sha256": "498a299182adc1e0c926b6dd736f42525f57e3996b06fe186a22defe65787216",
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

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "bab44559a15fdcca0a319e79a4efa7258121eebb6fafefb69219386c130a7a26",
  "candidate_sha256": "a7f85f5c8eda2daf50e2b88e1a2f7d60800e6d643c11a2d302eb47d00f536eb5",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "w03"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "bab44559a15fdcca0a319e79a4efa7258121eebb6fafefb69219386c130a7a26",
  "candidate_sha256": "a7f85f5c8eda2daf50e2b88e1a2f7d60800e6d643c11a2d302eb47d00f536eb5",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "w03"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

---

## medusa
Public issue: https://github.com/medusajs/medusa/issues/18629

Compare approved catalog image metadata with post-import projection before publishing inventory.

**Reference contract:** Image identity via approved stable SKU/image mapping; use separate metadata projection, not just CSV URLs.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key sku --key image_ref --json
python -m rowfox compare approved.csv fault.csv --key sku --key image_ref --json
python -m rowfox compare approved.csv missing.csv --key sku --key image_ref --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
sku,image_ref,metadata
s01,front,credit-A
s01,side,credit-B
s02,front,credit-C
```

### faithful.csv
```csv
sku,image_ref,metadata
s02,front,credit-C
s01,side,credit-B
s01,front,credit-A
```

### fault.csv
```csv
sku,image_ref,metadata
s01,front,
s01,side,
s02,front,credit-C
```

### missing.csv
```csv
sku,image_ref,metadata
s01,front,credit-A
s01,side,credit-B
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "a749d5cdd68b7215e157a2da5d7e1302d42027c07f6987764724c2c74f256a8e",
  "candidate_sha256": "afda4d24b5955e2ab3c4595ea4548e5dcb7ab2563461e0bbe199f4d490851831",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification.",
  "key_columns": [
    "sku",
    "image_ref"
  ]
}
```

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "a749d5cdd68b7215e157a2da5d7e1302d42027c07f6987764724c2c74f256a8e",
  "candidate_sha256": "72e7701bf314bcc15271438bd22202f71d1e8e41fb047feff72bbb99a6e7e46b",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 2,
  "findings": [
    {
      "code": "CHANGED_CELL",
      "row": [
        "s01",
        "front"
      ],
      "field": "metadata",
      "expected": "credit-A",
      "actual": ""
    },
    {
      "code": "CHANGED_CELL",
      "row": [
        "s01",
        "side"
      ],
      "field": "metadata",
      "expected": "credit-B",
      "actual": ""
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification.",
  "key_columns": [
    "sku",
    "image_ref"
  ]
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "a749d5cdd68b7215e157a2da5d7e1302d42027c07f6987764724c2c74f256a8e",
  "candidate_sha256": "f6649709ac21b78238d7b7eea2b026aadc0c5ad5a1abf512b570aebf784da512",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": [
        "s02",
        "front"
      ]
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification.",
  "key_columns": [
    "sku",
    "image_ref"
  ]
}
```

---

## metabase
Public issue: https://github.com/metabase/metabase/issues/91182

Compare exact grouped query output to pivot export; hold publication if accounts collapse.

**Reference contract:** Normalize both exports to identical long-form grain; no pivot backend executed.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key account --key channel --numeric total --json
python -m rowfox compare approved.csv fault.csv --key account --key channel --numeric total --json
python -m rowfox compare approved.csv missing.csv --key account --key channel --numeric total --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
account,channel,total
9007199254740992,online,10
9007199254740993,online,20
9007199254740994,retail,30
```

### faithful.csv
```csv
account,channel,total
9007199254740994,retail,30
9007199254740993,online,20
9007199254740992,online,10
```

### fault.csv
```csv
account,channel,total
9007199254740992,online,20
9007199254740994,retail,30
```

### missing.csv
```csv
account,channel,total
9007199254740992,online,10
9007199254740993,online,20
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "09439af89a4977b12f326180f0807f7b964628032385d02e926c6465a7a5b9d9",
  "candidate_sha256": "c71724e3931afdd5645c40c87b10eb3305d188622237fd2c95017e2bd38c9556",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [],
  "totals": [
    {
      "field": "total",
      "source": "60",
      "candidate": "60",
      "equal": true
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification.",
  "key_columns": [
    "account",
    "channel"
  ]
}
```

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "09439af89a4977b12f326180f0807f7b964628032385d02e926c6465a7a5b9d9",
  "candidate_sha256": "3a43d1afd88691bf0f9d2fbf14a518786dfcea5bb99cb2babad385c9e66bfd5f",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 1,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": [
        "9007199254740993",
        "online"
      ]
    },
    {
      "code": "CHANGED_CELL",
      "row": [
        "9007199254740992",
        "online"
      ],
      "field": "total",
      "expected": "10",
      "actual": "20"
    }
  ],
  "totals": [
    {
      "field": "total",
      "source": "60",
      "candidate": "50",
      "equal": false
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification.",
  "key_columns": [
    "account",
    "channel"
  ]
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "09439af89a4977b12f326180f0807f7b964628032385d02e926c6465a7a5b9d9",
  "candidate_sha256": "261f6da1bad323d8b2dcf1d74847ec12a305b62136e1947ede9957805f0235e3",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": [
        "9007199254740994",
        "retail"
      ]
    }
  ],
  "totals": [
    {
      "field": "total",
      "source": "60",
      "candidate": "30",
      "equal": false
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification.",
  "key_columns": [
    "account",
    "channel"
  ]
}
```

---

## prestashop
Public issue: https://github.com/PrestaShop/PrestaShop/issues/14922

Compare approved catalog snapshot against bulk edit export; hold reimport when status swaps.

**Reference contract:** Historical report for 1.7.x; confirm current relevance before a pilot.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key sku --json
python -m rowfox compare approved.csv fault.csv --key sku --json
python -m rowfox compare approved.csv missing.csv --key sku --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
sku,active
p1,1
p2,0
p3,1
```

### faithful.csv
```csv
sku,active
p3,1
p2,0
p1,1
```

### fault.csv
```csv
sku,active
p1,0
p2,1
p3,1
```

### missing.csv
```csv
sku,active
p1,1
p2,0
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "6a73298916baaa665657d52187db515df78578d46e2aa946120ca17d14e0d1b7",
  "candidate_sha256": "f1cbf6df225f473bfd98637308b63d5055444113c6467d1587c29a1239a3c19d",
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

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "6a73298916baaa665657d52187db515df78578d46e2aa946120ca17d14e0d1b7",
  "candidate_sha256": "c176b9fdafc0173f0222b7f6e82e109b6271010afec8d61413a457f6d65c2d37",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 2,
  "findings": [
    {
      "code": "CHANGED_CELL",
      "row": "p1",
      "field": "active",
      "expected": "1",
      "actual": "0"
    },
    {
      "code": "CHANGED_CELL",
      "row": "p2",
      "field": "active",
      "expected": "0",
      "actual": "1"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "6a73298916baaa665657d52187db515df78578d46e2aa946120ca17d14e0d1b7",
  "candidate_sha256": "dfb0f88cadd362d28dc1affcd3e726d998c46a9033899592f1fadbd1d57b1282",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "p3"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

---

## reloop
Public issue: https://github.com/reloop-labs/reloop/issues/224

Hold acceptance of import if a consent record is missing; never use this test to send messages.

**Reference contract:** Synthetic references only; no API rate-limit testing, contact access or sending.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key contact_ref --json
python -m rowfox compare approved.csv fault.csv --key contact_ref --json
python -m rowfox compare approved.csv missing.csv --key contact_ref --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
contact_ref,consent
c1,opt-in
c2,opt-out
c3,opt-in
```

### faithful.csv
```csv
contact_ref,consent
c3,opt-in
c2,opt-out
c1,opt-in
```

### fault.csv
```csv
contact_ref,consent
c1,opt-in
c3,opt-in
```

### missing.csv
```csv
contact_ref,consent
c1,opt-in
c2,opt-out
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "0634be7b4e2245c995fc59c7ac9539819f1a4c46bd5291166364567726729b7c",
  "candidate_sha256": "3d9552db8a7f0ad2cbb9a3c9c63f23ca246dd9869b40796abdf2b42a9285185b",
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

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "0634be7b4e2245c995fc59c7ac9539819f1a4c46bd5291166364567726729b7c",
  "candidate_sha256": "9774877d2b95cb75ef9a716133335a64acd47c23467085f8bf43af86cd2c8df3",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "c2"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "0634be7b4e2245c995fc59c7ac9539819f1a4c46bd5291166364567726729b7c",
  "candidate_sha256": "43b1b4fef994a110a1e238f50777b249826d9836770f93762954def9769f841c",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "c3"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

---

## signoz
Public issue: https://github.com/SigNoz/signoz/issues/13434

Check an independently enumerated log snapshot against completed export before accepting it.

**Reference contract:** An incomplete fixture models truncation; no HTTP or flush simulation.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key event_id --json
python -m rowfox compare approved.csv fault.csv --key event_id --json
python -m rowfox compare approved.csv missing.csv --key event_id --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
event_id,body
01,start
02,middle
03,end
```

### faithful.csv
```csv
event_id,body
03,end
02,middle
01,start
```

### fault.csv
```csv
event_id,body
01,start
02,middle
```

### missing.csv
```csv
event_id,body
01,start
02,middle
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "44c7621f87232f2ec2531d0a67a0f7c8876d6ea5ca3a5a926f17b87340e34a46",
  "candidate_sha256": "52ccc2dc4852aa29e64c1fb1a1de0dc7b2156bb164cd590581bd06b36afa49d4",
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

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "44c7621f87232f2ec2531d0a67a0f7c8876d6ea5ca3a5a926f17b87340e34a46",
  "candidate_sha256": "9ff3da1d8d981e4e29811fbd3084c9f98a261582874d5af172e0e3bc13dc6d5e",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "03"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "44c7621f87232f2ec2531d0a67a0f7c8876d6ea5ca3a5a926f17b87340e34a46",
  "candidate_sha256": "9ff3da1d8d981e4e29811fbd3084c9f98a261582874d5af172e0e3bc13dc6d5e",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "03"
    }
  ],
  "totals": [],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

---

## superset
Public issue: https://github.com/apache/superset/issues/45660

Compare approved canonical decimal query results to normalized export before distributing BI reports.

**Reference contract:** Illustrative numeric mismatch; date-typed cells require separate schema validation. Apache project, not a buyer entity.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key group_id --numeric metric --json
python -m rowfox compare approved.csv fault.csv --key group_id --numeric metric --json
python -m rowfox compare approved.csv missing.csv --key group_id --numeric metric --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
group_id,metric
a,3.5
b,19.8
c,3456.78
```

### faithful.csv
```csv
group_id,metric
c,3456.78
b,19.8
a,3.5
```

### fault.csv
```csv
group_id,metric
a,3.5
b,19799999237060500
c,3456.78
```

### missing.csv
```csv
group_id,metric
a,3.5
b,19.8
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "67da0431489a603c807dbf44608fdaed075f252d03c86bf4b70004720d2f10f8",
  "candidate_sha256": "e5493c40e525dd5d8090fc79a2c3f63337ad4764c3d5f4a4f701159881e6d4af",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [],
  "totals": [
    {
      "field": "metric",
      "source": "3480.08",
      "candidate": "3480.08",
      "equal": true
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "67da0431489a603c807dbf44608fdaed075f252d03c86bf4b70004720d2f10f8",
  "candidate_sha256": "d9a6150e005567d4fdb9ddf15f749caa8b1d0809deca118f7678aaaf361de948",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 1,
  "findings": [
    {
      "code": "CHANGED_CELL",
      "row": "b",
      "field": "metric",
      "expected": "19.8",
      "actual": "19799999237060500"
    }
  ],
  "totals": [
    {
      "field": "metric",
      "source": "3480.08",
      "candidate": "19799999237063960.28",
      "equal": false
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "67da0431489a603c807dbf44608fdaed075f252d03c86bf4b70004720d2f10f8",
  "candidate_sha256": "551b4a7a2f6d5172969ce3e2b676e1e744973a35f4393896c9bec0d9ce808a74",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "c"
    }
  ],
  "totals": [
    {
      "field": "metric",
      "source": "3480.08",
      "candidate": "23.3",
      "equal": false
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

---

## wealthfolio
Public issue: https://github.com/wealthfolio/wealthfolio/issues/3266

Compare legitimate repeated transactions using distinct authorized source occurrence IDs.

**Reference contract:** Do not fabricate transaction identity for a real bank CSV; if unavailable, define approved occurrence mapping first.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key transaction_ref --numeric minor --json
python -m rowfox compare approved.csv fault.csv --key transaction_ref --numeric minor --json
python -m rowfox compare approved.csv missing.csv --key transaction_ref --numeric minor --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
transaction_ref,day,merchant,minor
t1,2026-12-01,Cafe,450
t2,2026-12-01,Cafe,450
t3,2026-12-02,Bus,200
```

### faithful.csv
```csv
transaction_ref,day,merchant,minor
t3,2026-12-02,Bus,200
t2,2026-12-01,Cafe,450
t1,2026-12-01,Cafe,450
```

### fault.csv
```csv
transaction_ref,day,merchant,minor
t1,2026-12-01,Cafe,450
t3,2026-12-02,Bus,200
```

### missing.csv
```csv
transaction_ref,day,merchant,minor
t1,2026-12-01,Cafe,450
t2,2026-12-01,Cafe,450
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "8a3ac35d3e3766f3faa8781838d7eb7cd14029dcba1afc7a7d42f5e06671cfdd",
  "candidate_sha256": "aefdc74af2ab4ecb9167ba62bad5f1ec899ea6ad46ed71c0df240b0bc34c8bfe",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [],
  "totals": [
    {
      "field": "minor",
      "source": "1100",
      "candidate": "1100",
      "equal": true
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "8a3ac35d3e3766f3faa8781838d7eb7cd14029dcba1afc7a7d42f5e06671cfdd",
  "candidate_sha256": "67f30c81258d5934ab01d53d4f6301c2834807c90779d27adb9b1f4203b5a641",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "t2"
    }
  ],
  "totals": [
    {
      "field": "minor",
      "source": "1100",
      "candidate": "650",
      "equal": false
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "8a3ac35d3e3766f3faa8781838d7eb7cd14029dcba1afc7a7d42f5e06671cfdd",
  "candidate_sha256": "9f081073f829cdf63a699ff76cfef5133474a1f56d10401aa2dc93f9680bd7a2",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "t3"
    }
  ],
  "totals": [
    {
      "field": "minor",
      "source": "1100",
      "candidate": "900",
      "equal": false
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

---

## ydb
Public issue: https://github.com/ydb-platform/ydb/issues/62594

Compare independently validated accepted-row projection with staged output; unexpected records fail.

**Reference contract:** Generic invalid input acceptance fixture, not exploit or reproduction; reject invalid input independently.
This fixture is synthetic, not an upstream reproduction or proof of a present production defect.
Use the free local Rowfox 0.7.8 release in an isolated Python environment. From this directory:
```sh
python -m pip install rowfox==0.7.8
python -m rowfox compare approved.csv faithful.csv --key id --numeric approved_unsigned --json
python -m rowfox compare approved.csv fault.csv --key id --numeric approved_unsigned --json
python -m rowfox compare approved.csv missing.csv --key id --numeric approved_unsigned --json
```
Expected PASS / FAIL / FAIL; observed twice on one Linux host. No external service calls. 

For an optional test, keep any authorized real data locally and use an independent same-grain approved reference. This is not an official integration.

### approved.csv
```csv
id,approved_unsigned
v1,0
v2,5
v3,9
```

### faithful.csv
```csv
id,approved_unsigned
v3,9
v2,5
v1,0
```

### fault.csv
```csv
id,approved_unsigned
v1,0
v2,5
v3,9
rejected,0
```

### missing.csv
```csv
id,approved_unsigned
v1,0
v2,5
```

### faithful observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "PASS",
  "source_sha256": "8d2d888e1b448c898a915ebf13f8bc2d424f91eb15751970024348b48c9dd699",
  "candidate_sha256": "9dd63032bba4d2106c40368dca36f0fcb7c5124edd8e578ff01209e56d1b990c",
  "source_rows": 3,
  "candidate_rows": 3,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [],
  "totals": [
    {
      "field": "approved_unsigned",
      "source": "14",
      "candidate": "14",
      "equal": true
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### fault observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "8d2d888e1b448c898a915ebf13f8bc2d424f91eb15751970024348b48c9dd699",
  "candidate_sha256": "c252b41861a99f13250e28f75dc674cb8dd4311544dfe96227ff4cca3915d7a2",
  "source_rows": 3,
  "candidate_rows": 4,
  "matched_rows": 3,
  "missing_rows": 0,
  "added_rows": 1,
  "changed_rows": 0,
  "findings": [
    {
      "code": "ADDED_ROW",
      "row": "rejected"
    }
  ],
  "totals": [
    {
      "field": "approved_unsigned",
      "source": "14",
      "candidate": "14",
      "equal": true
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```

### missing observed
```json
{
  "schema": "reportrift.compare.v1",
  "status": "FAIL",
  "source_sha256": "8d2d888e1b448c898a915ebf13f8bc2d424f91eb15751970024348b48c9dd699",
  "candidate_sha256": "0bda5de1314b5a178991e51ed3bce159055c760c611725a24f7e7fb28cea64f4",
  "source_rows": 3,
  "candidate_rows": 2,
  "matched_rows": 2,
  "missing_rows": 1,
  "added_rows": 0,
  "changed_rows": 0,
  "findings": [
    {
      "code": "MISSING_ROW",
      "row": "v3"
    }
  ],
  "totals": [
    {
      "field": "approved_unsigned",
      "source": "14",
      "candidate": "5",
      "equal": false
    }
  ],
  "tolerance": "0",
  "scope": "Declared numeric tolerance; all other shared cells exact; row keys and column sets compared. Not semantic or source-truth verification."
}
```
