"""Phase 12, Track D: the track record of the wallets that buy a launch early.

For a launch at time t, the early buyers are the wallets with a buy swap in
the launch's pool by launch + 5 minutes. Each buyer's track record is its
earlier early-buyer positions whose outcome was known before t. An outcome
counts as known when the launch's 6-hour window has ended
(`launch_ts + 6 h < t`; DECISIONS.md, Phase 12, rule 2).

This is exact per launch: every launch gets its own as-of history, through
`merge_asof` with `allow_exact_matches=False`. The single-cutoff
approximation the plan allowed was not needed at this data size.

Rates are shrunk toward the population's as-of rate by the number of prior
positions:

    shrunk = (wallet_sum + K * prior) / (wallet_n + K)

Raw and shrunk values are kept side by side, per wallet, in
`buyer_history`.
"""
from __future__ import annotations

from datetime import timedelta

import numpy as np
import pandas as pd

from blocklens.store.write import LookaheadError

K = 5                     # shrinkage strength, in pseudo-positions
HIGH_LOSS = 0.5           # a buyer whose shrunk loss rate is above this is "loss-prone"
RETURN_CAP = 10.0         # +1000%, as the paper agent (resolver.RETURN_CAP)
OUTCOME_DELAY = timedelta(hours=6)

FEATURES = ["d_available", "d_no_history_share", "d_mean_loss_shrunk", "d_max_loss_shrunk",
            "d_share_loss_prone", "d_mean_return_shrunk", "d_log_mean_prior_positions"]


def outcome_return(ratio: float | None, loss: bool) -> float:
    """A buy at minute 5, valued at hour 6: the price ratio minus one, capped.
    With no ratio recorded, a buyer loss counts as -1 and anything else as 0."""
    if ratio is None or (isinstance(ratio, float) and np.isnan(ratio)):
        return -1.0 if loss else 0.0
    return float(min(max(ratio, 0.0), 1.0 + RETURN_CAP) - 1.0)


def history_events(positions: pd.DataFrame, outcomes: pd.DataFrame) -> pd.DataFrame:
    """One row per (wallet, resolved launch) the wallet bought early, at the
    time its outcome became known, with running totals per wallet and for the
    population. Totals include the row itself; a query strictly after
    `known_at` sees them.

    positions: wallet, token, launch_ts
    outcomes:  token, launch_ts, loss (0/1), ret
    """
    o = outcomes.assign(known_at=outcomes["launch_ts"] + OUTCOME_DELAY)[["token", "known_at", "loss", "ret"]]
    h = positions[["wallet", "token"]].drop_duplicates().merge(o, on="token", how="inner")
    h = h.sort_values(["known_at", "wallet", "token"], kind="mergesort").reset_index(drop=True)
    g = h.groupby("wallet", sort=False)
    h["w_n"] = g.cumcount() + 1
    h["w_loss"] = g["loss"].cumsum()
    h["w_ret"] = g["ret"].cumsum()
    h["p_n"] = np.arange(1, len(h) + 1)
    h["p_loss"] = h["loss"].cumsum()
    h["p_ret"] = h["ret"].cumsum()
    return h


def buyer_history(positions: pd.DataFrame, events: pd.DataFrame, targets: pd.DataFrame) -> pd.DataFrame:
    """Each target launch's early buyers with their as-of track record.

    targets: token, launch_ts (the as-of time, `as_of_ts`)
    Returns one row per (token, wallet): prior positions, raw and shrunk
    loss rate and mean return, and the time of the latest history row used
    (`last_known_at`, always before `as_of_ts`).
    """
    q = positions[["wallet", "token"]].drop_duplicates().merge(
        targets[["token", "launch_ts"]].rename(columns={"launch_ts": "as_of_ts"}), on="token")
    q = q.sort_values("as_of_ts", kind="mergesort").reset_index(drop=True)
    ev = events.sort_values("known_at", kind="mergesort")
    w = pd.merge_asof(q, ev[["wallet", "known_at", "w_n", "w_loss", "w_ret"]].rename(
        columns={"known_at": "last_known_at"}), left_on="as_of_ts", right_on="last_known_at",
        by="wallet", allow_exact_matches=False, direction="backward")
    p = pd.merge_asof(q[["as_of_ts"]], ev[["known_at", "p_n", "p_loss", "p_ret"]], left_on="as_of_ts",
                      right_on="known_at", allow_exact_matches=False, direction="backward")
    w["p_n"], w["p_loss"], w["p_ret"] = p["p_n"].to_numpy(), p["p_loss"].to_numpy(), p["p_ret"].to_numpy()
    late = w["last_known_at"].notna() & (w["last_known_at"] >= w["as_of_ts"])
    if late.any():
        r = w[late].iloc[0]
        raise LookaheadError(f"wallet history: {int(late.sum())} row(s) known at or after as_of_ts; "
                             f"first {r['wallet']} for {r['token']}: {r['last_known_at']} >= {r['as_of_ts']}")
    for c in ("w_n", "w_loss", "w_ret"):
        w[c] = w[c].fillna(0.0)
    prior_loss = (w["p_loss"] / w["p_n"]).fillna(0.0)
    prior_ret = (w["p_ret"] / w["p_n"]).fillna(0.0)
    w["loss_raw"] = np.where(w["w_n"] > 0, w["w_loss"] / w["w_n"].where(w["w_n"] > 0, 1), np.nan)
    w["ret_raw"] = np.where(w["w_n"] > 0, w["w_ret"] / w["w_n"].where(w["w_n"] > 0, 1), np.nan)
    w["loss_shrunk"] = (w["w_loss"] + K * prior_loss) / (w["w_n"] + K)
    w["ret_shrunk"] = (w["w_ret"] + K * prior_ret) / (w["w_n"] + K)
    return w


def token_features(history: pd.DataFrame, targets: pd.DataFrame) -> pd.DataFrame:
    """Per launch: aggregates over its early buyers. A launch with no early
    buyer in the swap log gets `d_available = 0` and NaN elsewhere (missing
    is a state, never zero)."""
    g = history.groupby("token")
    f = pd.DataFrame({
        "d_no_history_share": g["w_n"].agg(lambda s: float((s == 0).mean())),
        "d_mean_loss_shrunk": g["loss_shrunk"].mean(),
        "d_max_loss_shrunk": g["loss_shrunk"].max(),
        "d_share_loss_prone": g["loss_shrunk"].agg(lambda s: float((s > HIGH_LOSS).mean())),
        "d_mean_return_shrunk": g["ret_shrunk"].mean(),
        "d_log_mean_prior_positions": g["w_n"].agg(lambda s: float(np.log1p(s.mean()))),
        "early_buyers": g["wallet"].size(),
    })
    out = targets[["token", "launch_ts"]].rename(columns={"launch_ts": "as_of_ts"}).merge(
        f, left_on="token", right_index=True, how="left")
    out["d_available"] = out["early_buyers"].notna().astype(float)
    return out
