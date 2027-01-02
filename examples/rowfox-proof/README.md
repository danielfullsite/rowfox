# Rowfox Proof — experimental closed-bundle verification

**AI generates. Rowfox verifies.** This local experiment extends the existing
Delivery Passport concept with an explicit, independently reviewed inventory
of the complete *declared delivery directory*. It is not a new Rowfox engine,
a release, a signed attestation, or proof of correctness beyond declared checks.

## Why do this?

At the pinned source checkout, a valid contract checking export.csv and
report.md correctly returns PASS even if an unlisted other-report.md exists.
The contract never claimed to check extra files. If the delivery policy instead
requires a closed set of artifacts, Rowfox Proof should fail closed before
acceptance. The experiment verifies the independent policy pin, exact file names,
file byte hashes, existing Rowfox checks, and replay of their receipt. A recipient
with the trusted pin and source can recompute and compare the envelope.

## Measured local results

Source checkout: 28106e87ea28e692e994778ff7472efc1348615b (portable Python code;
version string 0.7.8). All eleven retrieved Python files were verified against Git
blob hashes. The published wheel was not installed for this experiment.

- 16/16 expected synthetic statuses: 4 PASS, 3 FAIL, 9 INVALID.
- Existing scoped contract PASS with an unlisted sidecar; closed bundle INVALID.
- Separate CLI calls: generate fixture, check PASS, replay PASS, then extra
  file INVALID (exit 2).
- An old proof is INVALID after a byte change even when reordered rows still
  pass a fresh verification. Editing the proof envelope also fails replay.
- No real AI model ran, no external project adopted it, and no competitor
  speed/accuracy comparison was performed.

Raw evidence: results.json. The wrapper uses the existing contract API; it
does not change Rowfox itself. The two expected filenames are deliberately
hardcoded in this initial demonstration. Do not use this as a production policy
engine, generic directory scanner or security sandbox.

## Reproduce

From the repository root in an isolated checkout (Python 3.10+; Linux shell example). The observed results use the pinned source revision above; use the same engine version and compare fresh results when testing newer revisions.

```sh
PYTHONPATH=. python examples/rowfox-proof/proof_lab.py test
# Use a new, nonexistent directory, with the same Python environment each time.
PIN=$(PYTHONPATH=. python examples/rowfox-proof/proof_lab.py demo ./proof-demo)
# The printed pin simulates a separately retained human approval.
PYTHONPATH=. python examples/rowfox-proof/proof_lab.py check --approved proof-demo/approval \
  --candidate proof-demo/candidate --pin "$PIN" --proof ./proof.json
PYTHONPATH=. python examples/rowfox-proof/proof_lab.py replay --approved proof-demo/approval \
  --candidate proof-demo/candidate --pin "$PIN" --proof ./proof.json
```

Run the verifier from a reviewed, trusted location, not candidate code.
Source and approval stay in a separate directory. Only synthetic data is in
the included results. The envelope may include exact values, hashes and counts;
do not share a private envelope without checking its contents and recipients.

## Promotion gates

1. Explicit manifest version and deterministic path rules; user reviews the
   allowed file list, check coverage and approved source digest independently.
   An artifact with no declared semantic check must be marked as such, not
   silently presented as fully validated. Never silently accept extra files.
2. Safe immutable staging, bounded file and aggregate limits, rejection of
   links/nested paths outside intended scope, resource limits and portable tests.
   This demo assumes stable authorized inputs; it does not solve concurrent
   changes, operating-system resource guarantees, authenticity or signing.
3. Test complete, missing, extra, changed, ambiguous and unsupported outputs;
   prove full verdict/receipt parity with portable and native implementations.
   Current reviewed contracts retain their small-file limits (16 MiB/50k rows).
   The 100M-row lab is a separate fixed-width ASCII prototype, not integrated.
4. Provide a single recipient-side entrypoint and clear coverage report with
   per-artifact checked/unverified/invalid outcomes. Preserve existing strict
   literal key and numeric policy semantics. Test installation and execution
   in actual agent clients and trusted CI on all platforms.
5. Ask opt-in external teams to use their own reviewed baseline for their next
   ordinary delivery, then observe repeat use. A merged PR or demo isn't a user.
6. Compare equivalent tasks and same result scope independently, measure
   latency, memory, spill and exact outcomes; publish losses too. 3x and
   100k stars are aspirations, not certified results.

The product's defensible promise is independent verification of the declared
deliverable, not a race to replace pandas or DuckDB.
