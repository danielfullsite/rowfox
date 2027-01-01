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
