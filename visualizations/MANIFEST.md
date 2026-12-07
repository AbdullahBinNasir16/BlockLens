# Visualizations manifest

One row per figure in the brief. **Claim** is the single sentence the figure supports; use it to match a slide sentence to its figure. Every built figure is in `figures/` as SVG, PDF and PNG (200 dpi), with a greyscale proof in `figures/greyscale/`.

Data: `queries.py` runs the read-only SQL and writes `data/*.json`; `build_all.py` renders only from those files and committed artefacts under `backend/reports/`.

| # | File | Claim | Data source | Status |
|---|---|---|---|---|
| 1 | `01_pipeline` | The system judges each launch once at minute 5 and trains on outcomes measured at hour 6. | visualizations/data/tier1.json; backend/reports/live_model_c2.json | built |
| 2 | `02_launch_timeline` | Rugs die after the minute-5 decision and well inside the 6-hour label window. | backend/reports/leakage_audit.json | built |
| 3 | `03_data_funnel` | Most of the attrition is outages and launches outside the scoreable population, not the model. | visualizations/queries.py → data/tier1.json | built |
| 4 | `04_time_to_rug` | In the research set, 0 of 20 observed rugs happened before minute 5; all 20 fell inside 6 hours. | backend/reports/leakage_audit.json | built |
| 5 | `05_censoring_split` | 47% of six-hour losses are dead before minute 5 and outside the product's domain; non-template scams are fast (84%), the template slow (11%). | backend/reports/censoring_exposure.json | built |
| 6 | `06_feature_importance` | (not built) | phase5/6 permutation importance artefact (report fig07) | not built: pending: awaiting the house-style check after Tier 1 |
| 7 | `07_feature_separation` | (not built) | live_prediction.features, labelled launches | not built: pending: awaiting the house-style check after Tier 1 |
| 8 | `08_same_block_buying` | (not built) | store swaps for one launch | not built: pending: awaiting the house-style check after Tier 1 |
| 9 | `09_concentration` | (not built) | live_prediction.features | not built: pending: awaiting the house-style check after Tier 1 |
| 10 | `10_funding_source` | (not built) | to be checked: funding labels in the store | not built: pending: awaiting the house-style check after Tier 1 |
| 11 | `11_cluster_graph` | (not built) | reports/cluster_cases.md (report fig10) | not built: pending: awaiting the house-style check after Tier 1 |
| 12 | `12_cluster_sizes` | (not built) | store clusters | not built: pending: awaiting the house-style check after Tier 1 |
| 13 | `13_comovement` | (not built) | co-movement artefact (report fig09) | not built: pending: awaiting the house-style check after Tier 1 |
| 14 | `14_lift_comparison` | (not built) | backend/reports/live_model_c2.json, same_window.json | not built: pending: awaiting the house-style check after Tier 1 |
| 15 | `15_pr_curves` | (not built) | C2 test window scores | not built: pending: awaiting the house-style check after Tier 1 |
| 16 | `16_calibration` | (not built) | backend/reports/live_model_c4.json | not built: pending: awaiting the house-style check after Tier 1 |
| 17 | `17_score_separation` | (not built) | C2 test window scores | not built: pending: awaiting the house-style check after Tier 1 |
| 18 | `18_temporal_split` | (not built) | live_prediction + outage table | not built: pending: awaiting the house-style check after Tier 1 |
| 19 | `19_cadence` | (not built) | backend/reports/decay_cadence.json | not built: pending: awaiting the house-style check after Tier 1 |
| 20 | `20_track_d_gate` | (not built) | Track D artefact | not built: pending: awaiting the house-style check after Tier 1 |
| 21 | `21_category_graph` | (not built) | backend/reports/category_landscape json | not built: pending: awaiting the house-style check after Tier 1 |
| 22 | `22_hype_series` | (not built) | backend/reports/category_hype_full.json | not built: pending: awaiting the house-style check after Tier 1 |
| 23 | `23_rwa` | (not built) | backend/reports/category_hype_full.json | not built: pending: awaiting the house-style check after Tier 1 |
| 24 | `24_disguise` | (not built) | backend/reports/category_disguise.json | not built: pending: awaiting the house-style check after Tier 1 |
| 25 | `25_quantum_wave` | (not built) | backend/reports/category_hype_full.json | not built: pending: awaiting the house-style check after Tier 1 |
