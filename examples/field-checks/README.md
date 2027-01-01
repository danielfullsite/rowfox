# Ten small regression checks

Each case runs selected upstream code on synthetic inputs, then compares CSV records with Rowfox. These are independent experiments. No upstream installation or endorsement is implied.

Use a disposable environment without secrets. Review the upstream source before running it. The probes execute code and check normalized SHA-256 against [the manifest](fixtures.json). They use no live databases, browser, credentials or network calls during the test. Python functions are isolated using the AST with service stand-ins. Node 24 runs the TypeScript or JS cases with local imports or mocked dependencies. This does not run upstream test suites.

From the Rowfox checkout with Python 3.12, for example

```sh
python -m pip install rowfox==0.7.6
git clone https://github.com/ErBharatMalhotra/open-source-ai-radar.git /tmp/radar-check
git -C /tmp/radar-check checkout --detach f70019f290c459652b1e026f340a4824e4bb7a7f
python examples/field-checks/probes.py radar /tmp/radar-check
```

For another case substitute the project, revision and case below. An exit code of zero means the observed behavior matched the assertions, including the expected FAIL reports for missing columns. A production gate must fail on those differences. Adapt [the Action](../../docs/action.md) to compare reviewed and generated CSVs in CI. Test raw headers, BOM, quoting and order separately when they matter.

| Case | Project revision | Observation |
| --- | --- | --- |
| applyflow | [3bdul7akeem20/ApplyFlow · f42f10ac](https://github.com/3bdul7akeem20/ApplyFlow/tree/f42f10ac11bdc15b813237c74d998f0f6dbf1529) | Two full-width rows, BOM and multiline Arabic survive both writers |
| radar | [ErBharatMalhotra/open-source-ai-radar · f70019f2](https://github.com/ErBharatMalhotra/open-source-ai-radar/tree/f70019f290c459652b1e026f340a4824e4bb7a7f) | Current schema passes. Requested radar_score and category are missing |
| incite | [galenphall/incite-legacy · d5f7457c](https://github.com/galenphall/incite-legacy/tree/d5f7457cda1dd3f44a40226a5ecd5c8f2ddf7e24) | Two papers agree after projecting JSON authors and optional fields to CSV |
| contrideck | [SiddheshCodes4554/ContriDeck · 15f72bc8](https://github.com/SiddheshCodes4554/ContriDeck/tree/15f72bc89cedd423c6c7360eb2e11f81bdf09720) | Escaping and column order pass. Direct empty CSV call throws with outcomes stubbed |
| agent | [Humaidi1/Agent-Vault · fa00ceb0](https://github.com/Humaidi1/Agent-Vault/tree/fa00ceb023eebfdaa1f300d7025011f901dd913f) | Text -42 is protected while numeric -42 stays numeric |
| slotly | [getslotly/slotly · bacdef10](https://github.com/getslotly/slotly/tree/bacdef104871debcd885a89ac9e79deb20fadffe) | Ordinary contact survives. International phone gains an apostrophe |
| spektra | [berameric/spektra · a0999b1f](https://github.com/berameric/spektra/tree/a0999b1fb085696d63dbeb4b9656e3018c8bf16d) | Mocked conversion with nonfinite factor preserves an empty last field |
| sidebarr | [PuraVidaThirteen/Sidebarr · c3312812](https://github.com/PuraVidaThirteen/Sidebarr/tree/c33128125d456931638adc4c53c7b9ba18d3e7d8) | Quoted CRLF survives. Single quoted empty record is filtered |
| luna | [aysartv-ctrl/Luna-AI · b64333d4](https://github.com/aysartv-ctrl/Luna-AI/tree/b64333d44cb7844a7bacf3a77ca6e33715af6987) | Sale preserves currency. Changing only Transaction currency yields identical bytes |
| mv | [chnm/mv-django · a81a077d](https://github.com/chnm/mv-django/tree/a81a077d717fe3cb831bb3be8e79736ab2152513) | Location column disappears in either header order |
