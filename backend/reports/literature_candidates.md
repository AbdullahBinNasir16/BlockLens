# Literature: what is on hand, and candidates to read (2026-11-25)

**Writing line:** this is a reading list, not a literature review.
- Bibliographic details were checked against the publisher, arXiv or an
  index on 25–26 Nov 2026.
- One-line summaries come from abstracts and search snippets, not from the
  full text.
- Read each paper before citing it, and check every number quoted here
  against the paper.
- Which papers to use, and what the report argues from them, is the
  team's work.

## 1. Already in `report/references/references.bib` (11 entries)

| Key | Paper |
|---|---|
| `xia2021` | Xia et al., "Trade or Trick? Detecting and Characterizing Scam Tokens on Uniswap Decentralized Exchange", Proc. ACM Meas. Anal. Comput. Syst. 5(3), art. 39, 2021. arXiv 2109.00229 |
| `mazorra2022` | Mazorra, Adan, Daza, "Do Not Rug on Me: Leveraging Machine Learning Techniques for Automated Scam Detection", *Mathematics* 10(6):949, 2022. arXiv 2201.07220 |
| `cernera2023` | Cernera et al., token spammers and snipers. arXiv 2206.08202 (slide 4) |
| `saito2015` | Saito and Rehmsmeier, "The Precision-Recall Plot Is More Informative than the ROC Plot When Evaluating Binary Classifiers on Imbalanced Datasets", PLOS ONE 10(3):e0118432, 2015 |
| `king2001` | King and Zeng, "Logistic Regression in Rare Events Data", *Political Analysis* 9(2):137–163, 2001 (prior correction for case-control samples) |
| `platt1999` | Platt, probabilistic outputs for SVMs (Platt scaling) |
| `lundberg2017`, `lundberg2020` | SHAP; TreeSHAP |
| `blondel2008` | Louvain community detection |
| `decisions`, `uniswapv4` | the project's decision log; Uniswap v4 |

The outline said only the deck's papers were on hand. That understated
it: the six academic papers above are in the bibliography.

## 2. On the proposal deck (slide 4): bibliography entries added 26 Nov

These were cited on the deck with no `.bib` entry. Entries now exist
(keys below), with authors taken from the arXiv listings. They do not
appear in the PDF until a chapter cites them:

| Short name | Identifier | Checked |
|---|---|---|
| Solana rugs (SolRugDetector), `chen2026solrug` | arXiv 2603.24625, Chen et al., Mar 2026 | Yes. 76,469 of 100,063 tokens from H1 2025 flagged (76%); the detector is checked against 117 hand-labelled rugs |
| TM-RugPull, `shoaei2026tmrugpull` | arXiv 2602.21529, Shoaei et al., Feb 2026 | Yes. 1,028 projects; features from the first half of each project's life, to avoid leakage |
| TON early warning, `yaremus2025ton` | arXiv 2509.01168, Yaremus, Li, Kalacheva, Vodolazov, Yanovich, "Detecting Rug Pulls in Decentralized Exchanges: Machine Learning Evidence from the TON Blockchain" (Sep 2025) | Yes (title, authors, date). DeDust and STON.fi data; early warning from minute-level data. Abstract: gradient boosting within the first five minutes of trading, AUC up to 0.891 (TVL-based labels). Matches the deck |
| Sybil, two-hop, `liu2025sybil` | arXiv 2505.09313, Liu, Huang, Fan, Wu, Tang, "Detecting Sybil Addresses in Blockchain Airdrops: A Subgraph-based Feature Propagation and Fusion Approach", IEEE ICBC 2025 | Yes |

## 3. Candidates, by topic

### Early rug-pull prediction: closest to this project's design

| Paper | Identifier | Why it may matter here (fact, not argument) |
|---|---|---|
| "Catching the Rug: Early Prediction of Fraudulent Memecoins on Solana via Machine Learning" | arXiv 2608.20271 | Predicts from a **5-minute window** after trading starts; 6.4 M tokens over 7 months. The same decision point as BlockLens, on another chain |
| "Early Rug Pull Detection on Solana" | arXiv 2611.13342 (Nov 2026; authors not confirmed) | Asks whether token-transfer **graph** structure improves minute-scale rug-pull prediction over non-graph models, and how that changes as the token population shifts. Abstract: within the first 12.5 minutes, rug and non-rug transfer graphs already differ in size, density, reciprocity and receiver-side centralisation. Compare: Figure 8 (graph null) and `honest_results.md` item 7 |
| Shoaei and Pishdar, "LROO Rug Pull Detector: A Leakage-Resistant Framework Based on On-Chain and OSINT Signals" | arXiv 2603.11324 (Mar 2026) | Frames rug-pull detection as forecasting under **temporal leakage** constraints, with calibrated risk. Same lead author as TM-RugPull. Compare: `honest_results.md` item 1 (censoring) |
| Lin et al., "CRPWarner: Warning the Risk of Contract-related Rug Pull in DeFi Smart Contracts" | IEEE TSE 50(6):1534–1547, 2024; arXiv 2403.01425 | Static bytecode analysis of rug-pull functions; built on 103 real events. A contract-level detector, unlike BlockLens's behaviour at minute 5 |
| RPHunter | arXiv 2506.18398 | Combines code and transaction analysis; 4,801 rug-pull tokens found |
| TokenScout | ACM CCS 2024 | Temporal graph neural network for **early** scam-token detection on Ethereum. A graph method at an early decision point; compare Figure 8 (graph null) |

### Scams and manipulation on DEXs: context

| Paper | Identifier | Note |
|---|---|---|
| Torres, Steichen, State, "The Art of The Scam: Demystifying Honeypots in Ethereum Smart Contracts" | USENIX Security 2019, pp. 1591–1607; arXiv 1902.06976 | Honeypot contracts. BlockLens uses GoPlus's honeypot simulation |
| La Morgia et al., "Pump and Dumps in the Bitcoin Era: Real Time Detection of Cryptocurrency Market Manipulations" | ICCCN 2020; arXiv 2005.06610 | Real-time pump-and-dump detection |
| La Morgia et al., "The Doge of Wall Street: Analysis and Detection of Pump and Dump Cryptocurrency Manipulations" | ACM TOIT 2023; arXiv 2105.00733 | Journal version, about 900 events |
| Daian et al., "Flash Boys 2.0: Frontrunning, Transaction Reordering, and Consensus Instability in Decentralized Exchanges" | arXiv 1904.05234 (venue: IEEE S&P 2020, not confirmed here) | Bots and MEV. Context for snipers and same-block buyers (`t_same_block_buyers`) |

### Sybil and coordinated wallets: relevant to Abdullah's detection pivot

| Paper | Identifier | Note |
|---|---|---|
| Liu and Zhu, "Fighting Sybils in Airdrops" | arXiv 2209.04603 (2022) | Accounts run by one operator show similar activity and regular transfer patterns |
| Zhou, Chen, Wu, Zhang, Cai, "ARTEMIS: Detecting Airdrop Hunters in NFT Markets with a Graph Learning System" | WWW 2024, pp. 1824–1834, doi 10.1145/3589334.3645597 | Graph neural network with multimodal NFT features; hunters labelled on Blur data |

### Method: the techniques BlockLens uses

| Paper | Identifier | Used for |
|---|---|---|
| Kaufman, Rosset, Perlich, Stitelman, "Leakage in Data Mining: Formulation, Detection, and Avoidance" | ACM TKDD 6(4), art. 15, 2012 (KDD 2011 version, pp. 556–563) | The censoring finding; learn–predict separation |
| Niculescu-Mizil and Caruana, "Predicting Good Probabilities with Supervised Learning" | ICML 2005, pp. 625–632, doi 10.1145/1102351.1102430 | Boosted trees are distorted; Platt vs isotonic calibration. Context for Figure 5 and Phase 11 score A |
| Moreno-Torres et al., "A Unifying View on Dataset Shift in Classification" | *Pattern Recognition* 45(1):521–530, 2012, doi 10.1016/j.patcog.2011.06.019 | The names of the shifts seen here: prior-probability shift (Phase 11's base rate going from 2.4% to 22.9%) and covariate shift |
| Nosek, Ebersole, DeHaven, Mellor, "The Preregistration Revolution" | PNAS 115(11):2600–2606, 2018, doi 10.1073/pnas.1708274114 | Pre-registration (Phases 8, 9 and 11; bundle detection) |

## Not found

The research-base document named in the Phase 8 brief does not exist in
the repository.
