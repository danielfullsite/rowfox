# Real playground captures

These unedited PNGs were captured from the actual offline Rowfox web playground by Chromium, not designed mockups. The captured element is the results panel, using the built-in swap example and its corrected export. Desktop viewport: 1280 × 900; mobile viewport: 390 × 844. Both use light and dark color schemes. Mobile is viewport emulation, not a physical iPhone or Safari test.

- [Source CI run](https://github.com/danielfullsite/rowfox/actions/runs/53268846080)
- Source revision: `379183b9cfb18e450a065d5e59374266957acab6`
- Original artifact SHA-256: `36fca55d981adec5b6211ab87a82c6eaca9e374d8cfb9f83b8257c531c91d3dd`
- Reproduction: [capture script](../../../web/readme-captures.py) and [CI workflow](../../../.github/workflows/readme-design.yml).

The script checks expected FAIL and PASS results, absence of horizontal overflow and browser errors before taking each capture.
