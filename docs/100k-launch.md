# Road to 100,000 earned stars

**Positioning:** Your AI says done. Prove it. One portable skill and deterministic
CLI for evidence before accepting an AI-generated deliverable. Do not market
Rowfox as a general AI correctness oracle.

## What actual 100k repos did

Jan 1, 2027 approximate public GitHub snapshots; popularity is not an adoption
metric. Primary links point to repo READMEs and published founder accounts.
The chronological accounts show what happened, not proof that any single tactic
caused the growth.

| Repo | Stars | Pattern to adapt |
|---|---:|---|
| [Superpowers](https://github.com/obra/superpowers) | 347k | Native marketplace, daily workflow, pressure-tested skills |
| [Karpathy Skills](https://github.com/multica-ai/andrej-karpathy-skills) | 244k | Recognizable AI failure, tiny usable solution |
| [Anthropic Skills](https://github.com/anthropics/skills) | 214k | Portable format, templates, distribution through native ecosystem |
| [MarkItDown](https://github.com/microsoft/markitdown) | 206k | One file-to-Markdown command, supported formats and optional extras |
| [Ollama](https://github.com/ollama/ollama) | 192k | One-command first result and integration catalog |
| [Agent Reach](https://github.com/panniantong/agent-reach) | 132k | One agent-readable prompt, localized docs, immediate workflows |
| [Caveman](https://github.com/JuliusBrussee/caveman) | 130k | Memorable claim, instant skill, visible demo and measurement |

### Best comparable paths

- Superpowers' [author launch, Oct 9 2025](https://blog.fsck.com/2025/10/09/superpowers/)
  coincided with Claude Code plugin support and showed a full workflow.
  The author reported [120k+ stars and ~300k marketplace installs, Mar 31 2026](https://blog.fsck.com/2026/03/31/slop-prs/)
  and [near 300k stars and 1.1M+ installs one year in](https://blog.fsck.com/2026/10/09/what-a-year/).
  Adapt the install and repeat workflow, not unsolicited AI-generated PRs.
- [Caveman's YC founder profile](https://www.ycombinator.com/founders/julius-brussee)
  reports 113k stars in six months from a solo 19-year-old founder, GitHub
  Trending/HN attention and external evaluations/integrations. Founder report,
  not an independently audited causal study.
- [MarkItDown's launch discussion](https://news.ycombinator.com/item?id=42410803)
  contains independent demonstrations of a single-command workflow.
- Agent Reach's public [HN submission](https://news.ycombinator.com/item?id=49207806)
  had little HN engagement despite its GitHub popularity. Do not treat Hacker
  News as a guaranteed acquisition mechanism.

Microsoft, Anthropic and well-known individuals have built-in audiences.
Rowfox starts without that distribution or proof of product-market fit.

## The first minute

1. Run the local demo and see an actual incorrect export rejected.
2. Install one project skill explicitly (no global agent config edits).
3. Verify the user's own source and candidate. Review the exact contract before
   creating an output; retain the digest outside the acting agent's control.
4. Generate a receipt and rerun next time the deliverable changes.

No registration, model API calls, or paid dependency in the core. The tool should
save the user from writing bespoke verification each time.

## Milestones are gates, not guaranteed schedules

| Goal | Prove before going wider |
|---|---|
| 0–100 | 10 independent own-data trials; 3 voluntary repeat users; 5/5 first results under 60 seconds in a controlled onboarding test |
| 100–1,000 | 5 independently reproducible external cases; no-install demo; first users publish or share without prompting |
| 1,000–10,000 | 3–5 verified agent harnesses; eligible marketplace listings; contributor-built useful integrations |
| 10,000–100,000 | Repeatable organic distribution and durable independent usage; measured release stories and external benchmarks |

At hypothetical conversion from qualified unique visitor to star of 2%, 5%, or
10%, the goal requires 5M, 2M, or 1M qualified visits respectively.
Measure actual GitHub Insights, not these assumptions. A clone, star, shared
video, or automated download is not an active user.

## Content engine (drafts; no publication authorized)

1. **The two numbers:** two historical weather rows change in opposite directions.
   The sum stays 11.7; the verifier flags both. Show the real recorded result in
   the first five seconds, not a generic introductory logo.
2. **The silent duplicate:** cite [csv-diff #31](https://github.com/simonw/csv-diff/issues/31).
   Show an identical duplicate accepted by a literal diff wrapper and rejected by
   Rowfox; credit csv-diff's intended scope. No unsupported accusations.
3. **The approved edit:** the agent may change one cell, not a second; even
   an unchanged output must fail. Demonstrate the seven actual cases in
   [this lab](../lab/authorized_changes_results.json).
4. **The receipts:** two different operators can reproduce the same approved
   contract result; changing candidate bytes makes the old receipt invalid.

Distribute only after a public release is approved: founder demo and first-person
technical post, launch discussions permitted by each community, then let real
use and external reproductions generate stories. Do not buy votes/stars,
exchange ratings, spam direct messages or mass-create PRs.

## Release gates

- Native Claude and Codex execution: not yet tested in both production clients.
- Hosted CI across OS/Python versions: workflows prepared; no run yet.
- Independent external trials: none credited yet.
- Marketplace listing: not submitted.
- Repo visibility and launch: private until owner approves.

## The 24-hour launch version

Aim ambitiously, without promising a star count. Publish only after the owner
approves visibility and the release gates are met. No paid amplification,
bulk outreach, artificial stars, vote requests or unsolicited AI comments.

| Window | Asset/action | Measure |
|---|---|---|
| Before hour 0 | Native installation and clean CI checks; actual converter issue proof; local demo and safe own-file path; founder's 20–30s video | 5/5 first runs <60s, no hidden setup |
| Hour 0–2 | Release README, pinned proof, founder video; one community launch where rules permit it | Unique visits, completed demo attempts, genuine questions |
| Hour 2–6 | Respond to real issues, reproduce requested public examples and document verified outcomes; no repeated pitches | First own-data checks, actual reproduction success |
| Hour 6–12 | Share case-specific findings, not repeated announcements; invite contributors through the project itself | Organic stars, contributor actions, unique activation |
| Hour 12–24 | Publish concise factual evidence if authorized; fix onboarding blockers only after reproducing | Visitors-to-stars, users-to-first-check, second use separately |

If no traffic comes, fix distribution and the launch asset. If traffic comes
but no one completes an own-data check, fix onboarding. If people run it but
don't return on another real delivery, change the value proposition rather
than chase a vanity metric.

A real first story: [MarkItDown #2532 and #2498](../lab/MARKITDOWN.md).
The actual 0.1.10 converter corrupts exact numbers or literal strings on the
published reproductions, and Rowfox blocks both directly with its native Markdown table verifier.
No general competitor superiority claims.

## 24-hour measurement sheet

Before launch, review every revision for private content, including this strategy.
Prepare a separate reviewed snapshot if the existing history is unsuitable.
Confirm permission before publishing. Do not start the clock for a private demo.
After public opening, record UTC counts from GitHub in a local CSV with
`observed_utc,stars` columns, ISO timestamps ending in Z and integer totals.
Start with the actual baseline. Capture H+1, 3, 6, 12, 18 and 24.
Run `python -m lab.launch_score launch-local.csv`. It reports net change, pace
and the remaining hourly requirement. Only the exact 24-hour observation
closes the run. Missing evidence means no verified result. No background
collection, posting, attribution, tracking pixels or vote requests.

- H+0 · Check the logged-out clone and mobile README. Release the 15-second
  [challenge](../release-media/README.md) only on authorized channels.
- H+1 · Show HN draft: “Show HN: Rowfox – Catch missing rows even when totals match”.
  Provide runnable files and answer technical questions personally.
- H+3 · Python community draft: “When 123456789.123 becomes 123456800 in
  Markdown, how do you verify a spreadsheet export?” Link both fixture
  outputs and faithful controls. Follow each community's self-promotion rules.
- H+6 · If traffic arrives but users stall, fix the first failed command.
- H+12 · Spanish draft: “El total sigue en 200. ¿Qué pedido desapareció?”
  Share a new verified example or a limitation. No repeated announcements.
- H+24 · Close the window. Separate earned stars, first checks with own
  data and voluntary automated rechecks. Review actual retention at day 30.
