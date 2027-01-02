# Three local post-export fidelity pilots (draft)

These are **original synthetic acceptance fixtures** for Rowfox 0.7.8. They are intended as optional, independent companion checks, not replacements for the upstream applications. No upstream product is executed by this kit, no organization supplied private files, and no team has accepted an own-data pilot. Prior AI-assisted technical feedback was posted only in the existing invited feedback threads below. Do not tag or notify maintainers again without their response.

## Run the 24 expected controls

In a fresh Python 3.12 environment:

```sh
python -m pip install rowfox==0.7.8
python demo.py
```

For each of three original fixtures, the script writes a trusted reference and a separate candidate into a temporary folder. It expects a faithful reordered candidate to PASS, a changed candidate with unchanged total to FAIL, an omitted row to FAIL, and a duplicated key to be INVALID. It repeats the procedure twice on the same machine. `results.json` stores the actual local statuses and exit codes. All data is fictional, and the result reports are redacted.

| Optional workflow | Independent reference | Stable key | Test mutation |
|---|---|---|---|
| [RIGOR](https://github.com/edmilsonkristovao-ship-it/Reposi-o-frem/issues/1#issuecomment-8314411765) | Approved report after schema decisions | `record_id` | Two decimal changes preserving 60.00 |
| [DataClean AI](https://github.com/amit-singh-ds/DataClean-AI/issues/5#issuecomment-8313128503) | Approved cleaned projection after source confirmation; excludes unresolved estimates according to the agreed scope | `order_id`, `line_id` | Two changes preserve total but substitute an estimate for a confirmed amount |
| [Data Health Monitor](https://github.com/gsaqlainpasha-collab/data-health-monitor/issues/1#issuecomment-8313253546) | Independently approved reading projection | `reading_id` | Two values changed at intact timestamps with unchanged total |

The fixtures illustrate complementary fidelity coverage. They do not imply defects in the upstream applications or independently reproduce their exporters. DataClean may intentionally impute or filter values; approve the transformation and include/exclude scope before comparing. For unresolved or duplicate identities, stop rather than invent keys. Data Health Monitor continues to be responsible for time-series checks; RIGOR retains its schema, ingestion and archival controls.

## A voluntary own-data trial

Keep the files in your own authorized disposable workspace. Define the comparison columns and keys independently of the generated output. Preserve the original source file; compare only the approved projection to the produced export on equal grain and schema. Run a faithful control and a deliberately modified disposable copy first. Then compare one ordinary export. Example for the synthetic RIGOR schema:

```sh
python -m rowfox compare approved.csv delivered.csv --key record_id --numeric amount --redact --json
```

For the DataClean exercise, use both `--key order_id --key line_id` and `--numeric amount`. For the time-series exercise, use `--key reading_id --numeric value`. Adapt these only if the keys and representation genuinely match the team's approved workflow. Treat a failed/incomplete/unavailable comparison as non-acceptance, not a PASS. Do not send files, record values, raw reports or credentials to Rowfox or to a public thread.

To evaluate recurring adoption, the team chooses two subsequent normal exports and runs the check without intervention. If useful, share only: comparison status, whether an independent source existed, whether the outcome changed a delivery decision, and whether the check ran again. All results are welcome, including failures and cases where the check adds no value. Discuss support/pricing only if the team independently expresses interest. No meetings, account, API key, paid service, or third-party application change is required to try the local examples.
