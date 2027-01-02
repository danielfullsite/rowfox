# Isolated canonical JSON escape fallback — draft

Existing native parser remains first. A separate optional extension is imported only if the existing JSON report route declines and either input contains a backslash. The fallback accepts only canonical simple JSON escapes in values; escaped headers/keys, alternative encodings (including unicode escapes), invalid UTF-8 and unsupported shapes delegate to portable validation. The fallback uses full literal byte comparisons for canonical values and decodes only materialized findings. The SIMD scanner checks quotes, backslashes and all raw control bytes.

The specialized experimental header is duplicated from the existing parser for isolation; before promotion it needs a maintainability review and a shared-parser strategy that does not perturb the primary native binary. No runtime claim until validated cross-platform.

Local exact report parity: 173 controls and 72 timed JSON cases, plus 600 additional deterministic mutated-byte checks against the portable reference. Larger airport JSON improved 8.41–18.09x over the previous engine across all six scenarios. Ordinary JSON median 1.030x; six of 60 ordinary ratios below 0.95 (minimum 0.874). The A/A control running the same baseline twice had nine of 60 ordinary ratios below 0.95, demonstrating timing noise; this does not establish per-case non-regression. A large VIX case also fell below 0.95. All raw results retained. Do not merge until controlled repeat resolves timing gate and code/security review plus CI pass exact head and tested base.

A combined local run with the selected CSV prototype is archived on the CSV draft (#28). These are independent draft branches, not a merged product release. Independent third-party reproduction is still outstanding.
