# Launch plan — draft, not published

The strongest inspiration is Agent Reach (https://github.com/Panniantong/Agent-Reach): one memorable capability, a simple agent skill, a CLI, multilingual docs, setup feedback. Its observed public count on Jan 1, 2027 was ~132k stars and ~11.9k forks. Those counts do not prove any particular growth tactic works or predict this project's reach.

Similar tools already exist. The docs skill (https://github.com/magnus919/agent-skills/tree/main/documents) validates Office/PDF deliverables, Helx (https://github.com/asno-dev/helx) is a broad artifact engine, and DeliverLint (https://deliverlint.com/) offers client-work review. Data versioning and reconciliation tools predate all of these. ReportRift deliberately narrows the initial promise to source-to-output preservation, cross-format exact comparisons, and repeatable user-approved evidence. Do not claim first-to-market.

Proposed repo title: **ReportRift — Give your AI agent unit tests for its work.**
Proposed description: **Catch missing rows, changed values and false totals in AI-generated CSV, JSON, Excel and reports. Local CLI + agent skill. No API keys.**

First public demo (synthetic, reproducible):
- Same total 200 both times.
- One missing row and one changed amount.
- One command catches both.
- Corrected file passes; report count still reveals a mismatch.
- Contract pins the approved source and specification.

Before public launch: review the license and information exposure, reproduce the archived code on independent developer machines, then have 5 consenting developers try it on their own approved input. Verify the first useful result and if anyone returns on a second deliverable. A repo trending or reaching 20k stars cannot be guaranteed. No outreach or launch until Daniel explicitly approves public release.

## 100,000+ stars is the ambition, not a forecast

We want users to share the tool because it catches errors they already care about. The metric chain is: independent visitors → own-data checks → second ordinary deliverable → a colleague receives a reproducible result → earned stars/net growth. Instrument no data by default. Keep opt-in counts and public repo traffic separate from accounts or proof of use.

Milestones: 5 unassisted own-file checks before launch; 10 externally verified repeat users before expanding formats; 100 repeat teams with multiple different workflows before serious community scale; 1k stars then 10k as distribution goals. 100k net stars at hypothetical 2%, 5%, or 10% visitor-to-star conversion implies approximately 5M, 2M, or 1M qualified visits. None of these conversion assumptions has been measured here.

The product should be famous for an immediately demonstrable capability. Lead with one real failing fixture and one repaired fixture. Make the playground open offline, use a portable skill, and make the second check easier than bespoke scripts. Learn from Agent Reach's clear capability, uv's narrow quickstart and reproducible value, and Supabase's contributor ecosystem. Source: https://github.com/astral-sh/uv and https://supabase.com/blog/supabase-how-we-launch . Do not promise trending, reuse private data, ask individual contributors to star for favors, generate spam, or publish without approval.

### Second reference: ARTEX
Daniel highlighted https://github.com/danielfullsite/ARTEX. The public fork's position is concise, with an evidence-led workflow, local/model-independent promise, install guide, screenshots, language links and explicit boundaries. Apply those *presentation and product* principles; do not copy its code/licensing, offensive security functionality or claim that its fork's star count validates ReportRift. Our corresponding flow: reviewed source → pinned contract → agent-produced candidate → deterministic checks → repeatable receipt. Show that flow in the first minute.

### Benchmark pattern: Obscura
Daniel also highlighted https://github.com/h4ckf0r0day/obscura and its visual benchmark card. Snapshot 1 ene 2027: Obscura 47.6k stars, Agent Reach 132.1k, MarkItDown 206k, anthropics/skills 214.3k according to each public GitHub page. Learn one-line positioning, simple proof, compatible entry points and good docs; do not infer causation or copy scraping/stealth functionality. ReportRift's honest comparison is the designed synthetic fault lab against an actual grand-total-only baseline: 7 of 7 valid failures flagged vs 1 of 7, 14 of 14 expected statuses overall. This is not a claim against a competing product or a population-level accuracy metric.

### Competitive reality (2027-01-01)

- [csv-diff](https://github.com/simonw/csv-diff): strong standalone literal
  row diff. Actual version 1.2 benchmark and issue reproductions in the lab.
- [pandas](https://pandas.pydata.org/docs/): the strong custom validator ties
  ReportRift on every authored case. The claim is reusable workflow and
  independent pinned evidence, not better numerical accuracy than pandas.
- [Aivact](https://github.com/Aivact/Aivact): explicit approved record-change
  contracts and independent verification. The overlap is material; its
  reported scope includes controlled data mutations and SQLite. ReportRift
  focuses on equivalent deliverable fidelity, grouped exports, report claims
  and replay across artifacts. Aivact was not executed or scored here.
- [excel-hygiene](https://github.com/BayramAnnakov/excel-hygiene): spreadsheet
  mechanical checks plus AI-assisted reasoning. ReportRift's XLSX scope is
  value-only against trusted source, deliberately not formula auditing.
  This project was not executed or scored here.

The launch headline should be "Your AI says done. Prove it." Evidence:
18/18 on a public data comparison, 4 unsafe accepts when csv-diff is used as a
delivery gate, a strong DIY baseline tie, two external issue reproductions,
three-artifact contract + receipt. No general superiority claims. The next
evidence must come from independent agent users testing their own deliverables.
