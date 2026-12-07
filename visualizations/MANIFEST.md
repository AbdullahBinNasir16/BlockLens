# Visualizations manifest

One row per figure in the brief. **Claim** is the single sentence the figure supports; use it to match a slide sentence to its figure. Every built figure is in `figures/` as SVG, PDF and PNG (200 dpi), with a greyscale proof in `figures/greyscale/`.

Data: `queries.py`, `queries_t2_4.py` and `queries_t5.py` run the read-only SQL and writes `data/*.json`; `build_all.py` renders only from those files and committed artefacts under `backend/reports/`.

| # | File | Claim | Data source | Status |
|---|---|---|---|---|
| 1 | `01_pipeline` | The system judges each launch once at minute 5 and trains on outcomes measured at hour 6. | visualizations/data/tier1.json; backend/reports/live_model_c2.json | built |
| 2 | `02_launch_timeline` | Rugs die after the minute-5 decision and well inside the 6-hour label window. | backend/reports/leakage_audit.json | built |
| 3 | `03_data_funnel` | Most of the attrition is outages and launches outside the scoreable population, not the model. | visualizations/queries.py → data/tier1.json | built |
| 4 | `04_time_to_rug` | In the research set, 0 of 20 observed rugs happened before minute 5; all 20 fell inside 6 hours. | backend/reports/leakage_audit.json | built |
| 5 | `05_censoring_split` | 47% of six-hour losses are dead before minute 5 and outside the product's domain; non-template scams are fast (84%), the template slow (11%). | backend/reports/censoring_exposure.json | built |
| 6 | `06_feature_importance` | Price run-up by minute 5 is the feature the model relies on most (drop 0.335 in PR-AUC); graph features carry little weight. | results/manifest.json (make_figures.py fig07_importance) | built |
| 7 | `07_feature_separation` | What the model checks: buyer count, first-buy delay, buyer concentration, same-block buying and buyers' history all shift for losses, and none separates them alone. | visualizations/queries_t2_4.py -> data/tier2_4.json | built |
| 8 | `08_same_block_buying` | A bot operation is visible in one picture: dozens of wallets buy in the creation block before anyone else can. | transfer + swap tables (queries_t2_4.py SAME_BLOCK_SQL) | built |
| 9 | `09_concentration` | Largest-wallet share alone cannot separate losses from survivors: the distributions share 66% of their area. | visualizations/queries_t2_4.py -> data/tier2_4.json | built |
| 10 | `10_funding_source` | (not built) | wallet.funding_source | not built: the store has no CEX or bridge labels: wallet.funding_source holds only unknown 1,114,113, cluster 9,125, fresh 5. Funding was never traced to ETH sources (the clusters are token-acquisition provenance), so the fresh/CEX/bridge/cluster/unknown split and its loss rates cannot be computed |
| 11 | `11_cluster_graph` | Bundling is visible as a graph: a single funder's wallets act together, so a holder count overstates independent buyers. | graph_edge, transfer, swap (queries_t2_4.py CLUSTER_SQL); reports/cluster_cases.md | built |
| 12 | `12_cluster_sizes` | Cluster sizes are skewed: median 2 wallets, largest 5,402. | wallet table (queries_t2_4.py CLUSTER_SIZE_SQL) | built |
| 13 | `13_comovement` | The clustering finds something real: cluster pairs co-move far more than random pairs, and a degree-preserving shuffle removes the effect. | backend/reports/cluster_validation.json | built |
| 14 | `14_lift_comparison` | On the registered window, live-1 scores 22.5× random against v1's 7.7×; launch type alone is 0.97×, no better than random once the template is excluded. | backend/reports/live_model_c2.json, same_window.json; queries_t2_4.py | built |
| 15 | `15_pr_curves` | live-1's precision-recall curve lies above v1's across recall; launch type alone sits at the base rate. | queries_t2_4.py -> data/tier2_4.json | built |
| 16 | `16_calibration` | On the template-free test, Brier went from 0.0145 before calibration to 0.0153 after (constant 0.0343); both beat the constant. | backend/reports/live_model_c4.json | built |
| 17 | `17_score_separation` | live-1 gives losses much higher scores than survivors; v1's two distributions overlap more. | queries_t2_4.py -> data/tier2_4.json | built |
| 18 | `18_temporal_split` | The train/test split is temporal: no test launch precedes any training launch, and the outage gaps and the excluded block-time window are visible. | queries_t2_4.py TIMELINE_SQL; decay_cadence.json | built |
| 19 | `19_cadence` | Lift depends on which period the model was trained on more than on how many days have passed; the post-break training windows score far higher on the 20–23 Nov test. | backend/reports/decay_cadence.json | built |
| 20 | `20_track_d_gate` | Adding wallet-history features changed PR-AUC by -0.132 [-0.201, -0.063] against a registered gate of +0.03: a clear, pre-registered negative result. | backend/reports/track_d.json | built |
| 21 | `21_category_graph` | Outside the template, oil and state-fund names lose 5.7% [4.5, 7.1] against a 2.2% base rate. | backend/reports/category_landscape.json | built |
| 22 | `22_hype_series` | RWA's share went from 8% (week of 09 Nov) to 20% (week of 30 Nov), as template-named launches rose from a few percent to a quarter of the record. | queries_t5.py -> data/tier5.json | built |
| 23 | `23_rwa` | RWA rose from 9% to 15% of launches between 13 and 25 Nov without template names; after that the extra share is template names. | backend/reports/category_hype_full.json | built |
| 24 | `24_disguise` | 482 launches with hidden characters lost 90.7% [87.7, 93.0], 6.6× the 13.7% base; inside the template, disguised 94.0% against plain 91.8%: a marker of the operation, not an independent signal. | backend/reports/category_disguise.json | built |
| 25 | `25_quantum_wave` | 466 quantum-named launches appeared on 3 to 5 Dec; none has a 6-hour outcome yet, so no loss rate is claimed. | queries_t5.py -> data/tier5.json | built |
