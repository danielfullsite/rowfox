# Keep the approval separate from the generated delivery

This is an **adaptation recipe**, not an installed workflow, a security boundary or a new Rowfox Action feature. The existing Action's literal row comparison is useful for a single export; this example addresses a different job involving a reviewed multi-artifact contract.

Use the included example locally first. Copy the reviewed `verify_delivery.py` into your trusted base, and put the contract, source, claims spec and independently approved `contract.sha256` in `approved/`. Arrange the four generated files in `delivery/`. Adjust the explicit file list, contract and criteria together for your own project; do not let the candidate create its own approval.

A reviewer chooses and protects the approval before the candidate exists. A PR-controlled workflow can change the verifier or its success criteria; merely adding a check on a PR is **not independent verification**. Use a trusted required workflow or external check controlled by the project owner, and review modifications to approval files and the check separately. This example assumes appropriately isolated execution, no secrets, and no candidate code execution. Do not use privileged `pull_request_target` with candidate execution. The staging logic rejects obvious symlinks and limits individual file sizes, but does not supply an OS sandbox or solve concurrent directory modification.

For a trusted workflow, the relevant read-only job structure is:

```yaml
name: Delivery Passport
on: pull_request
permissions:
  contents: read
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.base.sha }}
          path: reviewed
          persist-credentials: false
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.sha }}
          path: proposed
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - name: Install the tested version into an isolated environment
        run: |
          python -m venv "$RUNNER_TEMP/rowfox-env"
          "$RUNNER_TEMP/rowfox-env/bin/python" -m pip install rowfox==0.7.8
      - name: Verify only declared artifacts against the base approval
        run: |
          "$RUNNER_TEMP/rowfox-env/bin/python" reviewed/verify_delivery.py \
            --approved reviewed/approved --candidate proposed/delivery \
            --pin "$(cat reviewed/approved/contract.sha256)" \
            --output "$RUNNER_TEMP/delivery-evidence"
```

The SHA comes from a base revision already reviewed by the project owner. Do not read the contract, approved source, executable, pin, or dependencies from the candidate checkout. Pin the checkout/setup action revisions and package hashes according to your organization's trusted dependency policy; version pinning alone does not authenticate a supply chain. The merge checkout is for artifact bytes only, and must already contain the generated deliverables. A missing deliverable should block rather than run code from the proposal. No network or external data upload is required by the verifier itself. Hosted checkout/install require network access.

The job exits 0 only when every declared check and replay of the PASS receipt succeed. Exit 1 represents a failed check, exit 2 invalid input or an unsuccessful replay. The recipe intentionally does not upload evidence: even redacted receipts contain hashes/counts. The reviewer decides if evidence can be retained or shared. It is not a signed attestation or general correctness proof.

The local demonstration in [run_cases.py](run_cases.py) was executed with Rowfox 0.7.8; the YAML above has **not** been deployed or tested on hosted Actions. For a recurring adoption pilot, first run and review with one real source/export on a disposable local copy, then independently verify that the check runs on the next normal delivery.
