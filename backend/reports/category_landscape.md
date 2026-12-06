# Category landscape: what each declared narrative is worth (2026-12-06)

**Scope:** analysis and figures only. Nothing here touches the model, the
scorer or `buyer-loss-v1`. The as-of prior is built and leak-tested, but not
evaluated and not a feature. It can become a feature only by clearing a gate
registered first, on a different day.

**Numbers:** `reports/category_landscape.json` (`python -m scripts.category_landscape`).
Validation: `reports/category_validation.json`.
Names: `token_metadata`, fetched by `python -m scripts.category_fetch`.
Taxonomy: `blocklens/category/taxonomy_v1.yaml` (timestamped 2026-12-06 17:40 UTC, before any loss rate was computed).
Classifier: `blocklens/category/classify.py`.

**Headline:**
- A launch's name is a **self-label**: what the deployer claims, not a
  verified property. A token calling itself ZK may well be a ponzi.
- What is measured here is **what each claim is worth**: how often launches
  making that claim lost buyers half their money within six hours.

## 1. Coverage: 46% of resolved launches make a classifiable claim

| Population | Resolved launches | With at least one category | Coverage | Without the generic "Infra" words |
|---|---:|---:|---:|---:|
| All | 14,690 | 6,799 | **46.3%** | 41.6% |
| Template excluded | 12,830 | 5,959 | **46.4%** | 41.1% |

- **Resolved** means an exact 6-hour label, among launches scored within 6 h
  and inside `resolver.VALID_SQL`.
- **Fetch:** name and symbol were read for all 17,114 resolved launches. 3
  reads failed and 23 returned only one of the two fields.
- **Coverage is a lower bound.** The classifier misses about a third of the
  claims a reader sees (recall 65% in section 2).
- **The other 54%** are names with no readable narrative ("Rainbow",
  "Slock", "AX1"), or bare tickers. Their loss rate (2.26% without the
  template) is the same as the base rate.

## 2. Classifier agreement on 150 launches: 74%

**Sample:** 150 resolved launches, drawn with seed `SEEDS.phase12`.

**Labeller:** labelled from name and symbol only, without seeing the
classifier's output, by what the name claims.
- **The labeller is Claude (the coding assistant), not a human.** Claude
  also wrote the keyword lists, so this check is not independent of them.
- A human pass on the same 150 (`reports/category_validation_labels.csv`) is
  the stronger check.

**Results:**

| Measure | Value |
|---|---:|
| Identical category sets | **74%** (111 of 150) |
| Agree on "any category vs none" | 82% |
| Precision, all categories pooled | 85% (63 of 74) |
| Recall, all categories pooled | 65% (63 of 97) |

**Errors:**
- **Mostly misses:** compounds and long-tail memes ("catwifmask", "Gangster
  Spongebob", "Nemotron Crescent", "p(doom)"), and chains outside the list
  (Injective, Terra).
- **A few false positives:** "Trust in Trump" and "Sock and Pussy 500" put in
  RWA, and "Lista DAO" put in Social.
- **No tuning:** the keywords were not tuned on this sample, which would
  overfit the check.

## 3. The category table

**Why two columns:** the template family (`FAMILY_V2_SQL`, 84.5% losses)
names itself into RWA, so it would decide that category. Both columns are
shown.
- **"What the claim is worth"** is the template-excluded column.
- **Base rates:** 2.24% template-excluded (12,830 resolved, 288 losses);
  13.65% for all (14,690, 2,005).
- **Interval:** Wilson 95%.
- **Lift** is the category's loss rate divided by the base rate.
- **Under 30 resolved** is reported as insufficient.

| Category | Launches | Resolved | Losses | Loss rate, template excluded [95%] | Lift | Loss rate, all | Weekly share of launches (range) |
|---|---:|---:|---:|---:|---:|---:|---|
| RWA | 1,698 | 1,584 | 74 | **4.7%** [3.7, 5.8] | 2.1× | 32.8% (2,358) | 11 to 16% |
| · Oil and state funds | 1,362 | 1,249 | 71 | **5.7%** [4.5, 7.1] | 2.5× | 37.3% (1,995) | |
| · Equities and ETFs | 348 | 347 | 4 | 1.2% [0.5, 2.9] | 0.5× | 20.4% (445) | |
| · Metals | 36 | 36 | 1 | 2.8% [0.5, 14.2] | | 2.8% | |
| Meme | 1,427 | 1,417 | 11 | **0.8%** [0.4, 1.4] | 0.35× | 0.8% | 10 to 12% |
| · Animals | 851 | 845 | 9 | 1.1% [0.6, 2.0] | 0.5× | | |
| · Celebrity and politics | 185 | 184 | 2 | 1.1% [0.3, 3.9] | | | |
| Infra | 1,081 | 1,057 | 12 | 1.1% [0.7, 2.0] | 0.5× | 2.0% | |
| · Launchpads | 289 | 286 | 8 | 2.8% [1.4, 5.4] | | | |
| Majors | 1,015 | 995 | 12 | 1.2% [0.7, 2.1] | 0.5× | 1.2% | 3.5 to 9% |
| · Stablecoin names | 381 | 368 | 2 | 0.5% [0.2, 2.0] | 0.25× | | |
| · Wrapped | 124 | 122 | 2 | 1.6% [0.5, 5.8] | | | |
| AI | 912 | 901 | 17 | 1.9% [1.2, 3.0] | 0.8× | 6.7% (952) | 6 to 8% |
| · Agents | 330 | 328 | 8 | 2.4% [1.2, 4.7] | | 2.4% | |
| · Model brands | 260 | 258 | 5 | 1.9% [0.8, 4.5] | | 16.8% (309) | |
| DeFi | 275 | 258 | 9 | 3.5% [1.9, 6.5] | 1.6× | 3.5% | |
| Gaming | 245 | 240 | 5 | 2.1% [0.9, 4.8] | | 4.4% | 1 to 4% |
| · Gambling | 66 | 66 | 0 | 0% [0, 5.5] | | | |
| Self-declared test or rug | 159 | 153 | 2 | 1.3% [0.4, 4.6] | | | |
| Privacy | 123 | 123 | 6 | 4.9% [2.3, 10.2] | 2.2× | 10.6% (132) | 0 to 2% |
| Get rich | 112 | 111 | 4 | 3.6% [1.4, 8.9] | | | |
| Social | 82 | 80 | 2 | 2.5% [0.7, 8.7] | | | |
| Quantum | 36 | 36 | 0 | 0% [0, 9.6] | | | |
| ZK | 31 | 31 | 0 | 0% [0, 11.0] | | | |
| DePIN | 11 | 11 | | insufficient | | | |
| AI / Robotics, RWA / Bonds | 27, 11 | | | insufficient | | | |

**Lift column:** a lift is shown only where the interval is short enough
to say something.

**Weekly share:** the range of the 7-day rolling share, template-excluded
(section 4).

## 4. The two figures

**Graph:** `reports/figures/category_graph_template_free.{pdf,svg}` and
`category_graph_all.{pdf,svg}`, with greyscale proofs in `figures/greyscale_proof/`.
- **Nodes:** categories are circles, subcategories are squares.
- **Area** is launches.
- **Shade** is the loss rate, on a sequential scale whose lightness falls
  monotonically, so it reads in greyscale. The base rate is marked on the
  colour bar.
- **Blue chords** are co-occurrence: launches claiming both categories, with
  width for the count and only pairs with at least 5 shown. **Dashed lines**
  are the hierarchy.
- **Hatched nodes** have under 30 resolved.
- **Strongest co-occurrences:** Infra with Majors (191), Majors with RWA (181),
  DeFi with RWA (84).

**Hype:** `reports/figures/category_hype_all.{pdf,svg}` and
`category_hype_template_free.{pdf,svg}`.
- Small multiples of the 7-day rolling share of launches claiming each
  category, 26 Oct to 25 Nov 2026.
- **Denominator is resolved launches, not all launches.** You asked for
  resolved launches only, so names were fetched for those. Weeks with
  heavier resolver coverage weigh more. Shares within a week are still
  comparable.

**Two versions of the hype series. Say which is shown:**

| Version | Built from | Files |
|---|---|---|
| **Full record (use this one)** | Every logged launch, scored or not: 101,634, from 19 Oct to 5 Dec 2026. It does not depend on resolver coverage. | `category_hype_full_record.{pdf,svg}`, `category_rwa_test_full_record.{pdf,svg}`; `reports/category_hype_full.json` (`python -m scripts.category_hype_full`) |
| Resolved only | Resolved launches only, 26 Oct to 25 Nov. Weeks with heavier resolver coverage carry more weight. | `category_hype_all`, `category_hype_template_free` |

**The template on the full record.** Unscored launches have no minute-5
reserve, so the template cannot be flagged on them directly.
- **The full record uses a measured proxy:** an exact match on a template
  launch's name and symbol (105 distinct names).
- **On scored launches,** the proxy is 93% template (precision) and catches
  100% of template launches (recall).
- **Its limit:** new template names never seen among scored launches are
  missed.

**The RWA re-test on the full record (2026-12-07): the finding survives
only in part.** The resolved-only claim was that the RWA wave is one
operation. On the full record:
- **From about 25 Nov,** RWA's high share (about 19 to 22% of launches) is
  template-named launches. With them removed, RWA falls to about 7%.
- **But from about 13 to 25 Nov, RWA rose without them too,** from about 8%
  to 16%.
  - Of the 471 of those launches that were scored, **none** are template.
  - They are fund and stock lookalikes: "National Oil Truts Fund", "Seal
    Fund", "United States Energy Fund", "SPX6900", "ArcStocks".
- **So "the RWA wave is one operation" is too strong.** A real RWA
  narrative rise in mid-November came first. The template then made up most
  of RWA launches from late November.
- **What the resolved-only panel showed** (template-free RWA flat at 11 to
  16%) came from its coverage weighting.

**New on the full record:**
- **A quantum wave in December:** from about 0.2% to 1.8% of launches in
  the first week of December, 478 launches ("Post-Quantum BIPS", "Quantum
  Resistant Ledger", "Quantum Cat").
  - 24 of the 45 that were scored are template launches.
  - Most have not resolved, so their loss rate is not known.
- **The Gaming bump in mid-November** (GTA 6) is confirmed.
- **AI's share fell** from about 6% to 3% in early December.

**Earlier readings from the resolved-only panels:**
- **Majors names fell out of fashion:** 9% of launches in late October, 2 to
  3.5% by late November, with or without the template.
- **Meme's apparent decline is dilution.** It falls from 11% to 7% with the
  template, but is flat at 10 to 12% without it.
- **Privacy faded:** 1.8% to under 0.5%.
- **Gaming had a mid-November bump:** 1% to 3 to 4%, with GTA 6 names.
- **AI is steady:** 6 to 8% throughout.

**These resolved-only readings are superseded where the full record
differs:**
- **Meme falls even with template names removed** (about 10% to 5% by
  early December), so it is not only dilution.
- **Majors is uneven** (7% to 4%, back to 9%, then 4%), not a steady fall.
- **AI** is steady until late November, then falls (see above).

## 5. The as-of prior (built, leak-tested, not used)

**Definition:** for category c at time t, the loss rate of c's launches
whose label resolved strictly before t. It is shrunk toward the global loss
rate of everything resolved before t: (losses + 30 × base) / (n + 30). Small
categories therefore stay near the base rate.

**Leakage test (mandatory):** passed, 0 mismatches.
- 500 seeded (launch, category) priors per population were recomputed by
  brute force.
- Every contributor resolved strictly before t, and the counts agree exactly.
- No launch contributes to its own prior. It resolves 6 h after t at the
  earliest.

**At the latest launch** (template-excluded), the prior ranges:
- from 0.6% for Meme (1,221 prior members)
- to 4.9% for RWA (1,374);
- Quantum, with 31 members, is held at 1.1%, near the base rate.

**Not evaluated.** Its predictive value is a question for a registered
gate.

## 6. One line per category worth saying

- **Oil and state funds: the riskiest claim, even without the template.**
  5.7% loss rate on 1,249 resolved, 2.5× the base rate. With the template
  it is 37%.
  - These are names like "United States Oil Index", "National Oil Trust
    Fund" and "U.S. Oil Reserve".
  - Many of them are written with invisible hair-space characters
    ("Nation al Oi l Tru s t Fu n d").
- **Invisible characters in the name or symbol: 482 launches, 90.7% losses
  [87.7, 93.0], 96% of them the template.** This is a formatting signal, not
  a narrative. Figure: `reports/figures/category_disguise.{pdf,svg}`;
  numbers in `reports/category_disguise.json`.
  - **Lift is 6.6×**, against the 13.65% base rate of all resolved launches.
    That is the matching base, because the 482 include the template. Against
    the template-free 2.24% it would be 40×, but that compares a template
    group with a non-template base.
  - **A marker of the operation, not an independent risk signal.** Inside
    the template, disguised names lose 94.0% (464) against 91.8% for its
    undisguised names (1,396).
  - **What it is evidence of is deliberate evasion:** characters a reader
    cannot see, inserted to get past name filters. That is a different
    claim, and still a valuable one.
  - **Outside the template,** 18 launches carry it, with 1 loss. That is too
    few to generalise from. Most are Tether impersonations (a right-to-left
    override makes "TDSU" display as "USDT") that never traded.
  - **The claim is that the dominant operation disguises its names,** not
    that scammers in general do.
- **Meme is the safest claim.** 0.8% [0.4, 1.4] on 1,417 resolved, about a
  third of the base rate. Animal names are 1.1%.
- **Stablecoin names (USD, USDT, USDP) are also low:** 0.5% [0.2, 2.0] on 368.
- **AI is at the base rate:** 1.9% [1.2, 3.0] on 901.
  - With the template, "Model brands" is 16.8%, because the template
    launches "AnthropicAI".
  - Claiming AI is worth nothing either way.
- **Privacy, DeFi and Get rich sit above the base rate,** but their
  intervals include it (n = 111 to 258). They are not distinguishable yet.
- **Quantum (0 of 36) and ZK (0 of 31) are uninformative, not safe.** Their
  intervals reach about 10%.
- **DePIN barely exists on Base:** 11 resolved launches in seven weeks.

## Limits

- **Keywords:** derived from the first 2,400 names fetched, a uniform hashed
  sample. The coverage figure is therefore in-sample for those 2,400.
- **Validation labeller:** an LLM, not a human (section 2).
- **Fetch method:** plain batched `eth_call`s over keyless endpoints.
  Multicall3 has no code at its canonical address on any of the four pooled
  endpoints (checked 2026-12-06), so it was not used.
- **Window:** only seven weeks of resolved launches, 26 Oct to 25 Nov for
  the rolling series. Any wave longer than that is invisible here.
