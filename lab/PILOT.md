# Rowfox private pilot: reproduce, then try your own files

**Voluntary validation.** No account, model APIs, uploads, production access,
payment, star, endorsement, or meeting required. The repository remains private
until its owner approves public release. Testers may use an owner-authorized ZIP
or invitable private access. Never send actual customer data or secret values.

## 5 pilot archetypes (not confirmed users)

1. Data analyst exporting two CSV versions (preserve exact row IDs and values).
2. Finance operations using synthetic invoices/settlements (exact decimals,
   duplicate and missing rows; no real account data).
3. ETL engineer comparing CSV/JSON exports before and after a transformation.
4. Agent developer checking an output table plus a JSON manifest and report.
5. Spreadsheet-heavy operations testing reviewed XLSX values against an export.

## 15-minute async session

1. Download the approved ZIP or clone the explicitly authorized repository.
2. Run `python -m rowfox demo`. Record elapsed time from opening the README to
   first FAIL and corrected PASS. Record any errors or abandoned attempts.
3. Use locally controlled, public or synthetic files. Choose the exact unique
   key and required numeric columns before checking. Run one known-good
   candidate and one known-bad candidate; record only a result status and time.
4. If the tool catches something unexpected, independently verify it against
   the original input. Do not send raw input or personal identifiers.
5. Optionally run Rowfox during the next ordinary change without a reminder.
   A repeat on real own-data work is the primary retention signal.

## Independent blinded comparison, preregister before seeing outcomes

Each participating team supplies or creates 6 new cases (30 total), a mix of
valid equivalences, real changes and invalid inputs. Keep the expected
classification withheld until both tools have been run. Use 2 comparable
strata or alternate order (Rowfox first vs. a competent custom pandas validator
first) to reduce learning bias. Each reviewer sets the acceptance policy up
front. Count setup, first correct decision, adapting a rule, and correcting
the candidate. Include abandonments in denominator; do not hide failures.

Primary gate: zero unsafe passes, false alarms no greater than pandas, and
>=30% lower median first-correct-decision time. No claim if not met.
Self-reported speed or software execution timing is **not** this user result.

## Minimal record (anonymous; share only with consent)

| Participant alias | Archetype | Own data? | Case batch | Expected | Actual | Time to first correct decision/min | Ease | Second real use UTC |
|---|---|---|---|---|---|---:|---|---|
| | | | | | | | | |

External activation definition: ran against own authorized data, observed
and used decision. Recurrence: another ordinary delivery checked voluntarily.
Do not count a star, clone, demo, internal run or assisted reproduction as
recurrence. Current independent Rowfox participants: **0 verified**.

## Draft invitation (not sent)

Would you like to test a local tool that catches changes in AI-generated files
even when totals still match? Rowfox is a source-grounded verifier. The test
takes about 15 minutes, async, and you can use public/synthetic or locally
anonymized data you control. No upload, key, cost or production integration.
Choose a rule, run one correct and one intentionally wrong output, then tell
us whether it caught the difference and roughly how long it took. If it helps,
repeat it on your next ordinary task. No star or endorsement requested; no
problem if you decline. Share only sanitized metrics if you consent.

## Blind test worksheet

Run `python -m lab.pilot_score --template > pilot-local.csv` outside the files
you share. A reviewer privately assigns the same frozen 30 case labels for
each participant before work starts. Use two comparably difficult batches of
15, with valid and invalid deliveries in each. The assigned tool order
alternates across five teams. Hide the answers until the reviewer scores
the first decision. Enter PASS or BLOCK (FAIL and INVALID both block).
Record ABANDON explicitly. Time to first correct decision includes setup
on the first case, diagnosing mistakes and fixing rules. Record time for
a proposed rule change separately. Use positive seconds for both fields.
Record 0/1 for own data and a later voluntary automatic run, with consent.
Leave all source data and actual identities out. A self-report needs
independent evidence before counting a recurring user.

Run `python -m lab.pilot_score pilot-local.csv`. Missing, duplicated or
inconsistent records invalidate the worksheet. Any abandonment prevents
a win. Review the individual team medians too. These 150 observations
come from five teams, not 150 independent users.
