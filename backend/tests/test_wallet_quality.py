"""Phase 12, Track D: the as-of rule (DECISIONS.md, Phase 12, rules 2 and 3)."""
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest

from blocklens.model import wallet_quality as wq
from blocklens.store.write import LookaheadError

T0 = datetime(2026, 11, 1, tzinfo=timezone.utc)
H = timedelta(hours=1)


def frames(launches, buys):
    """launches: token -> (hours after T0, loss); buys: (wallet, token)."""
    lt = {k: T0 + v[0] * H for k, v in launches.items()}
    positions = pd.DataFrame([{"wallet": w, "token": t, "launch_ts": lt[t]} for w, t in buys])
    outcomes = pd.DataFrame([{"token": k, "launch_ts": lt[k], "loss": v[1], "ret": -1.0 if v[1] else 0.5}
                             for k, v in launches.items() if v[1] is not None])
    targets = pd.DataFrame([{"token": k, "launch_ts": lt[k]} for k in launches])
    return positions, outcomes, targets


def run(launches, buys):
    p, o, t = frames(launches, buys)
    ev = wq.history_events(p, o)
    h = wq.buyer_history(p, ev, t)
    return h.set_index(["token", "wallet"]), wq.token_features(h, t).set_index("token")


def test_outcome_counts_only_after_its_six_hour_window():
    # a at 0h; b at 5h (a's outcome not known yet); c at 6h (exactly 6h: not
    # known, strictly before); d at 7h (known)
    h, _ = run({"a": (0, 1), "b": (5, 0), "c": (6, 0), "d": (7, 0)},
               [("w", "a"), ("w", "b"), ("w", "c"), ("w", "d")])
    assert h.loc[("b", "w"), "w_n"] == 0
    assert h.loc[("c", "w"), "w_n"] == 0
    assert h.loc[("d", "w"), "w_n"] == 1 and h.loc[("d", "w"), "w_loss"] == 1


def test_no_history_row_known_at_or_after_as_of():
    rng = np.random.default_rng(0)
    launches = {f"t{i}": (float(rng.uniform(0, 200)), int(rng.random() < 0.3)) for i in range(300)}
    buys = [(f"w{rng.integers(0, 40)}", t) for t in launches for _ in range(5)]
    h, _ = run(launches, buys)
    used = h[h["w_n"] > 0]
    assert len(used) > 100
    assert (used["last_known_at"] < used["as_of_ts"]).all()
    # brute force: the count of prior known outcomes per (token, wallet)
    p, o, _ = frames(launches, buys)
    known = o.assign(k=o["launch_ts"] + wq.OUTCOME_DELAY)
    pw = p.drop_duplicates(["wallet", "token"])
    for (tok, w), row in h.sample(200, random_state=1).iterrows():
        t = T0 + launches[tok][0] * H
        mine = set(pw.loc[pw["wallet"] == w, "token"])
        expect = int((known["token"].isin(mine) & (known["k"] < t)).sum())
        assert row["w_n"] == expect


def test_own_outcome_never_used():
    h, _ = run({"a": (0, 1)}, [("w", "a")])
    assert h.loc[("a", "w"), "w_n"] == 0


def test_shrinkage_and_no_history_share():
    # x lost at 0h; at 10h, w1 has one prior loss, w2 has none
    h, f = run({"x": (0, 1), "y": (10, 0)}, [("w1", "x"), ("w1", "y"), ("w2", "y")])
    r = h.loc[("y", "w1")]
    assert r["loss_raw"] == 1.0
    assert r["loss_shrunk"] == pytest.approx((1 + wq.K * 1.0) / (1 + wq.K))  # population prior = 1/1
    assert np.isnan(h.loc[("y", "w2"), "loss_raw"])
    assert f.loc["y", "d_no_history_share"] == 0.5
    assert f.loc["y", "d_available"] == 1.0


def test_missing_buyers_is_a_state_not_zero():
    p, o, t = frames({"a": (0, 1), "b": (10, 0)}, [("w", "a")])
    ev = wq.history_events(p, o)
    f = wq.token_features(wq.buyer_history(p, ev, t), t).set_index("token")
    assert f.loc["b", "d_available"] == 0.0
    assert np.isnan(f.loc["b", "d_no_history_share"])


def test_lookahead_raises():
    p, o, t = frames({"a": (0, 1), "b": (10, 0)}, [("w", "a"), ("w", "b")])
    ev = wq.history_events(p, o)
    ev.loc[:, "known_at"] = ev["known_at"] - timedelta(days=1)   # fine: earlier
    wq.buyer_history(p, ev, t)
    bad = ev.copy()
    orig = pd.merge_asof

    def leaky(left, right, **kw):   # a merge that ignores the strict bound
        kw["allow_exact_matches"] = True
        out = orig(left, right, **kw)
        if "last_known_at" in out:
            out["last_known_at"] = out["as_of_ts"]
        return out
    pd.merge_asof = leaky
    try:
        with pytest.raises(LookaheadError):
            wq.buyer_history(p, bad, t)
    finally:
        pd.merge_asof = orig


def test_outcome_return():
    assert wq.outcome_return(2.0, False) == 1.0
    assert wq.outcome_return(50.0, False) == wq.RETURN_CAP
    assert wq.outcome_return(None, True) == -1.0
    assert wq.outcome_return(None, False) == 0.0
