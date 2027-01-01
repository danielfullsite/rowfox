# Check the playground and swap example

From the Rowfox repository root, use Python 3.10+ and Node 20+ with Python available as `python`. No API keys or package installs are required.

```sh
python web/build.py
git diff --exit-code -- docs/playground.html
node web/test.cjs
node web/ui-test.cjs
node web/cases.cjs
python examples/swap/verify.py
```

The page is generated from the HTML template, engine and UI in `web/`. Edit those sources and commit the rebuilt page. The UI test simulates DOM events. For a visual check, open the standalone HTML in a browser. Select each scenario, change an input, and verify that both downloads stay disabled until a new check completes.

The swap example tries every assignment and ordering for three IDs with distinct amounts. The larger suite checks 11 synthetic scenarios at 100 input values each against their expected status. It covers the common CSV subset. A browser summary contains counts and a verdict, with no IDs, headers or cell values. It is editable and cannot certify the source data.

## Check a reviewed pair of CSVs in another repository

Add a step after checking out your files and setting up Python in an isolated CI environment. Adjust the paths, key and numeric column to match your approved schema.

```yaml
- name: Verify order amounts
  run: |
    python -m pip install rowfox==0.7.4
    python -m rowfox compare approved.csv export.csv --key id --numeric amount
```

Keep the approved input under separate review. Exit 0 means a match under these options. A difference or invalid input fails the step. Use synthetic data for public runs because CLI output can include cell values.
