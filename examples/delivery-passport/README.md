# Rowfox — Delivery Passport

**The agent delivers. A separate verifier decides whether the declared checks pass.**

This is a reproducible demonstration and adoption recipe using the existing Rowfox 0.7.8 API, not a new engine feature or signed certification. The input is the public 1,461-row Seattle weather dataset already distributed in Rowfox, derived from NOAA observations (weather categories synthesized upstream), under its original public-domain data license: [source at pinned upstream commit](https://github.com/vega/vega-datasets/blob/a735a05fc80c88d30a3deed8496cd4e18025103c/data/seattle-weather.csv). Source SHA-256: `0845078a290b48e3149ab8639966824110a251db4e06fc144c06ebb534af23be`.

## Reproduce (Python 3.10+, isolated environment)

```sh
python -m venv .venv
# Activate the virtual environment for your platform.
python -m pip install rowfox==0.7.8
python examples/delivery-passport/run_cases.py new-evidence
```

The released package was independently executed in a clean Linux Python 3.12 environment. All ten candidate bundles are generated locally from public rows. No actual model API was called, no third-party repository modified and no CI was executed remotely. [results.json](results.json) records the observed results; the new evidence directory contains locally generated artifacts. Evidence includes exact local receipts; **do not publish receipts for private files without review** (even with redaction, hashes and counts remain).

![Delivery gate 10/10 and row-only comparison 5/10 scoped outcomes](scorecard.svg)

## What was measured

| Check | Result |
|---|---|
| Valid control deliveries (incl. decimal spelling and row/group reorder) | 3/3 accepted |
| Injected incomplete/incorrect deliveries | 7/7 blocked |
| Strict row-only comparator for those same ten deliveries | 5/10 expected accept/block outcomes; 5 incomplete/incorrect bundles passed the row check because their rows were unchanged |
| Pinned five-check delivery gate | 10/10 expected exit/status outcomes |
| Candidate self-reapproved its own altered data | Self-pinned contract returned PASS; separately pinned base gate returned FAIL |
| Replay fresh receipt, then change only candidate bytes | PASS, then INVALID |

This is **not a competitor leaderboard**. Another tool or custom verifier could implement the same policy. It demonstrates why validating a file alone is not a substitute for a delivery-level gate. The defects were authored deliberately; they were not discovered in production or produced by three named models. The independent pin is a lab control, not human approval.

## Adopt this pattern in an actual project

1. Put the approved source, claim spec, and reviewed contract in a separate trusted folder or base revision; retain the contract digest independently.
2. The agent produces only the declared output artifacts in a delivery folder. It does not generate its own approval.
3. Run the verifier from the trusted base. This example stages only four explicit candidate files, validates the approved contract pin, blocks FAIL or INVALID, and independently replays a successful receipt against identical staged bytes.
4. In PR automation, use separate base and merge checkouts and run the verifier from the reviewed base. Configure a trusted required workflow/check independently of the proposed branch; do not execute candidate scripts or use privileged `pull_request_target` execution. Never treat a PR-controlled workflow or a mutable reference as independent approval. No secrets or write permissions are needed. A [CI recipe](ci-recipe.md) explains the integration. This example was tested locally, not deployed in CI; the staging policy is not an OS sandbox and must be used in appropriate isolation.
5. A real adoption counts when an external developer uses their **own** source/contract, activates this during ordinary work, and returns unprompted on their next delivery. Downloads and PRs are signals, not adoption.

Example for the generated known-good fixture (new output path, after running the commands above):

```sh
python examples/delivery-passport/verify_delivery.py --approved new-evidence/approved --candidate new-evidence/valid --pin 72b00f7340f6f6a9ad6bdef0fc613b89fb5df6d41b5f9beac23a628c7c794083 --output fresh-verification
```

Only declared checks are evaluated. The verifier does not establish source truth, arbitrary report semantics, authenticity or a signed attestation; an independently retained receipt is replayable evidence, not proof of a model's global correctness.
