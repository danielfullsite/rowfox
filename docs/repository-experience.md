# Repository experience: measure before claiming

Our targets are 3 seconds to understand the purpose, 10 to understand the value, 30 to try it, 60 to verify your own data, one reproducible command for the evidence audit, and under five minutes to configure an integration. These are goals, not certified human timings.

## Automated comparative protocol

Compare the public GitHub README at fixed revisions of DuckDB, Polars, the prior Rowfox release of the README, and the candidate. These projects have different purposes; compare discovery and first-use friction, not engine capability.

- Fresh Chromium desktop (1365 × 900) and WebKit iPhone 15 emulation, dark theme, three independent contexts per revision. Record navigation-to-visible README time and the location of each predefined target relative to the start of the README: purpose, first example, install route, benchmark route. Record pixels, viewport heights and whether fully visible initially. This measures **discoverability**, not comprehension or reading speed.
- For Rowfox, test the actual browser demo (FAIL then corrected PASS), then paste synthetic user-like inputs and run the check. Measure from navigation to verified status including the deterministic scripted interactions. Generate and validate the workflow YAML; do not claim that a configuration draft has activated CI for a real repository.
- Compare fresh Python environments on the same Linux runner: install the pinned Rowfox 0.7.8 and current DuckDB/Polars releases, run each tool's small purpose-appropriate check on synthetic CSV data. Record individual environment setup, install, first execution and package versions, including failures. Network and package sizes affect installation. This is **not** a comparison of equivalent engine work, or a human onboarding study.
- Audit raw evidence with `python web/verify-release-evidence.py`. Actual timing reproductions require the pinned environment and inputs in [BENCHMARKS](../BENCHMARKS.md).

The machine report and screenshots are artifacts of the [README visuals workflow](https://github.com/danielfullsite/rowfox/actions/workflows/readme-design.yml). Published benchmark outcomes are not changed. No human adoption, speed ranking, or comprehension claim follows from these scripted measurements.

## Human study (not yet run)

Use a randomized order with independent developers unfamiliar with the projects, no coaching and the same device/network. Ask participants to explain each product unaided, find the first runnable example, run a small check, verify their own authorized synthetic data, locate the evidence, and configure their chosen integration in a disposable project. Time from the repository opening, record failures and abandoned attempts, and collect median and range. Never collect private files or personal data. Publish the sample size and all results before making comparative claims.
