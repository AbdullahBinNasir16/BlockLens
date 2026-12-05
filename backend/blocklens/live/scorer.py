"""Live scoring of new Base launches at launch + 5 minutes.

The only place the research models meet live data. Two signals, and
nothing else, because they are the two Phase 5 and 6 could defend:

* **Launch type**, read at minute 0. A self-deployed token, whose deployer
  holds withdrawable liquidity, was liquidity-pulled 109 times in 113 in
  the held-out cohort; a launchpad token, minted and given locked liquidity
  in one transaction, 0 times in 74.
* **Buyer-loss risk**, scored once at minute 5 by `buyer_loss_v1`: will a
  buy at this price be worth half or less six hours after launch?

A pool gets a number only when the scoring conditions of the training data
hold. Otherwise it gets the reason it was not scored, and that reason is
shown to the user rather than a guess.

Features come from `token_features.token_row`, the same code the model was
trained with, after backfilling the pool's first five minutes into the
store. Live tokens are recorded in `token_sample` as stratum `live` with an
exclusion reason, so research queries never pick them up.
"""
from __future__ import annotations

import json
import threading
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import joblib
from sqlalchemy import text

from ..ingest import chain as chain_ingest
from ..ingest import dexscreener as ds_ingest
from ..ingest.budget import Budget
from ..ingest.evm import UNISWAP_V4_POOL_MANAGER, V3_SWAP, V4_SWAP
from ..ingest.sources import PooledRpcSource
from ..model import token_features as tf
from .. import chain_time
from ..label import extraction as ex
from ..sampling import design as d
from ..store.db import session_factory
from . import resolver
from .alerts import Notifier
from .explain import Explainer

CHAIN = "base"
MODEL_PATH = Path("data/models/buyer_loss_v1.joblib")
# The frozen artefact's out-of-time PR-AUC (0.758) came from a run that was
# never committed; the committed figure script gives 0.796 on the same 57
# tokens (honest_results.md item 9). The artefact stays frozen; the value the
# committed code reproduces is added beside it, from the manifest.
MANIFEST_PATH = Path(__file__).resolve().parents[3] / "results" / "manifest.json"
STATE_PATH = Path("data/live_launches.json")
LOOKBACK_SECONDS = 3600         # first start: the last hour
KEEP_HOURS = 6
POLL_SECONDS = 60
CONTEXT_REFRESH_SECONDS = 3600
STABLES = {"0x833589fcd6edb6e08f4c7c32d4f71b54bda02913",
           "0xd9aaec86b65d86f6a7b5b1b0c42ffa531710b6ca"}


def with_reproduced(meta: dict, manifest: Path = MANIFEST_PATH) -> dict:
    """The artefact's metadata plus `reproduced_pr_auc` on the out-of-time
    check, when the manifest has it. The artefact itself is never changed."""
    try:
        oot = json.loads(manifest.read_text(encoding="utf8"))["figures"]["decay"]["oot_mar1_apr17"]
    except (OSError, KeyError, ValueError):
        return meta
    out = dict(meta)
    val = dict(out.get("validation") or {})
    if "out_of_time" in val and oot.get("pr_auc") is not None:
        val["out_of_time"] = {**val["out_of_time"], "reproduced_pr_auc": oot["pr_auc"]}
        out["validation"] = val
    return out


@dataclass
class Launch:
    token: str
    pool: str
    dex: str
    quote: str
    created_block: int
    launch_ts: str
    status: str = "waiting for minute 5"
    launch_type: str | None = None          # "launchpad" | "self-deployed"
    risk: float | None = None               # buyer-loss probability
    swaps_by_cutoff: int | None = None
    buyers_by_cutoff: int | None = None
    run_up_by_cutoff: float | None = None
    scored_at: str | None = None
    notes: list[str] = field(default_factory=list)
    # Phase 10: the score's anatomy (live/explain.py), set when scored.
    why: dict | None = None


class Scorer:
    def __init__(self) -> None:
        art = joblib.load(MODEL_PATH)
        self.model, self.meta = art["model"], with_reproduced(art["meta"])
        self.explainer = Explainer(self.model, self.meta["features"])
        self.notifier = Notifier()
        self.launches: dict[str, Launch] = {}
        self.scanned_to: int | None = None
        self.last_run: str | None = None
        self.last_error: str | None = None
        self._ctx: tf.Context | None = None
        self._ctx_at = 0.0
        self._lock = threading.Lock()
        self._features: dict[str, dict] = {}
        self.forward: dict | None = None
        self._load()

    # ---- persistence -------------------------------------------------------

    def _load(self) -> None:
        try:
            doc = json.loads(STATE_PATH.read_text(encoding="utf8"))
            self.scanned_to = doc.get("scanned_to")
            for k, v in doc.get("launches", {}).items():
                l = Launch(**v)
                # launch times written before the block-time fix were computed
                # at 2 s a block; the block's real time replaces them
                l.launch_ts = chain_time.dt_of(l.created_block).isoformat()
                self.launches[k] = l
        except (FileNotFoundError, ValueError, TypeError):
            pass

    def _save(self) -> None:
        STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        doc = {"scanned_to": self.scanned_to,
               "launches": {k: asdict(v) for k, v in self.launches.items()}}
        STATE_PATH.write_text(json.dumps(doc), encoding="utf8")

    # ---- the loop ---------------------------------------------------------

    running = False

    def run_forever(self) -> None:
        self.running = True
        while True:
            try:
                self.tick()
                self.last_error = None
            except Exception as e:  # noqa: BLE001 - the loop must survive a bad tick
                self.last_error = f"{type(e).__name__}: {str(e)[:200]}"
            time.sleep(POLL_SECONDS)

    resolver_last_run: str | None = None
    resolver_last_error: str | None = None

    def run_resolver_forever(self) -> None:
        """Outcomes, the forward record and the paper agent, on their own loop
        so that resolving never delays scoring. Shares the RPC pacing."""
        while True:
            try:
                rpc = PooledRpcSource(Budget(max_calls=50_000))
                head = rpc.block_number() - 5
                with session_factory()() as s:
                    n = resolver.resolve(s, rpc, self._context(s), head)
                    self.forward = resolver.scoreboard(s)
                    self.forward["paper_agent"] = resolver.paper_agent(s)
                self.resolver_last_run = datetime.now(timezone.utc).isoformat()
                self.resolver_last_error = None
            except Exception as e:  # noqa: BLE001 - the loop must survive a bad pass
                n = 0
                self.resolver_last_error = f"{type(e).__name__}: {str(e)[:200]}"
            # busy while there is a backlog, idle when caught up
            time.sleep(5 if n else POLL_SECONDS)

    def tick(self) -> None:
        rpc = PooledRpcSource(Budget(max_calls=20_000))
        clock = d.Clock(rpc)
        # The block-time clock must agree with the chain. Base changed its block
        # time once without warning and the feed silently asked a different
        # question for 11 days (DECISIONS.md, 2026-11-16); if it happens again,
        # nothing is scored and /api/health shows why.
        if abs(clock.drift) > chain_time.MAX_DRIFT_S:
            raise RuntimeError(f"block-time clock is {clock.drift:+.0f} s off the chain at block "
                               f"{clock.head}: Base's block time has changed; scoring stopped")
        # A few blocks behind the head: endpoints disagree about the tip, and the
        # log endpoint refuses ranges past its own.
        head = clock.head - 5
        start = self.scanned_to + 1 if self.scanned_to else chain_time.block_after(head, -LOOKBACK_SECONDS)
        # discover in 1,000-block steps
        b = start
        while b <= head:
            w = d.Window(id="live", stratum="live", round=0, week=-1,
                         start_ts=clock.ts_of(b), start_block=b)
            hi = min(head, w.end_block)
            for c in d.discover(rpc, w, to_block=hi):
                if c["created_block"] > hi:
                    continue
                key = c["token_address"]
                if key in self.launches:
                    continue
                launch = Launch(token=key, pool=c["pool_key"], dex=c["dex"],
                                quote=(c.get("quote_address") or "").lower(),
                                created_block=c["created_block"],
                                launch_ts=clock.ts_of(c["created_block"]).isoformat())
                if d.degenerate_start(c):
                    launch.status = "not scored: pool initialised at an untradeable price"
                with self._lock:
                    self.launches[key] = launch
            b = hi + 1
        self.scanned_to = head

        with self._lock:
            pending = list(self.launches.values())
        # A launch already past its six-hour mark (an outage) is not scored: its
        # outcome exists, so a score could not count, and screening a backlog
        # would delay the launches that still can (DECISIONS.md, Phase 8 note).
        horizon = chain_time.block_after(head, -resolver.WINDOW_SECONDS)
        missed = [l for l in pending
                  if l.status == "waiting for minute 5" and l.created_block < horizon]
        for l in missed:
            l.status = "not scored: missed during an outage (past its 6-hour mark)"
        if missed:
            with session_factory()() as s:
                for l in missed:
                    resolver.record(s, launch=l, model_version=self.meta["version"],
                                    features=None, reserve_cutoff=None)
                s.commit()
        due = [l for l in pending
               if l.status == "waiting for minute 5" and head >= d.cutoff_block(l.created_block) + 5]
        if due:
            self._screen(rpc, due)
            with session_factory()() as s:
                ctx = self._context(s)
                for l in due:
                    if l.status == "waiting for minute 5":
                        self._score(s, rpc, ctx, l, clock)
                    if self.notifier.should_alert(l):
                        self.notifier.send(l)
                # Phase 8: every final status is logged once, scored or not
                for l in due:
                    if l.status == "waiting for minute 5":
                        continue
                    rc = None
                    if l.status == "scored":
                        rc = resolver.reserve_at(rpc, token=l.token, pool=l.pool, dex=l.dex,
                                                 block=d.cutoff_block(l.created_block))
                    resolver.record(s, launch=l, model_version=self.meta["version"],
                                    features=self._features.pop(l.token, None), reserve_cutoff=rc,
                                    explanation=l.why)
                s.commit()
        # Resolution runs on its own thread (run_resolver_forever): since the
        # 0.2 s blocks a 6-hour outcome is ~216 log requests, and done here it
        # held minute-5 scores back by a median of 149 minutes.
        self._prune(clock)
        with self._lock:
            self.last_run = datetime.now(timezone.utc).isoformat()
        self._save()

    def _context(self, s) -> tf.Context:
        if self._ctx is None or time.monotonic() - self._ctx_at > CONTEXT_REFRESH_SECONDS:
            self._ctx = tf.Context(s, CHAIN)
            self._ctx_at = time.monotonic()
        return self._ctx

    def _screen(self, rpc, due: list[Launch]) -> None:
        """Swaps by minute 5, for every due pool, in a few filtered queries."""
        lo = min(l.created_block for l in due)
        hi = max(d.cutoff_block(l.created_block) for l in due)
        counts: dict[str, int] = {l.pool: 0 for l in due}
        v4 = [l.pool for l in due if l.dex == "uniswap-v4"]
        v3 = [l.pool for l in due if l.dex == "uniswap-v3"]
        b = lo
        while b <= hi:
            top = min(b + rpc.log_span - 1, hi)
            for i in range(0, len(v4), 60):
                for log in rpc.get_logs(addresses=[UNISWAP_V4_POOL_MANAGER], from_block=b,
                                        to_block=top, topics=[V4_SWAP, v4[i:i + 60]]):
                    counts[(log.get("topics") or ["", ""])[1].lower()] = \
                        counts.get((log.get("topics") or ["", ""])[1].lower(), 0) + 1
            for i in range(0, len(v3), 60):
                for log in rpc.get_logs(addresses=v3[i:i + 60], from_block=b,
                                        to_block=top, topics=[V3_SWAP]):
                    counts[log["address"].lower()] = counts.get(log["address"].lower(), 0) + 1
            b = top + 1
        for l in due:
            l.swaps_by_cutoff = counts.get(l.pool, 0)
            if not l.swaps_by_cutoff:
                l.status = "not scored: no trades in the first 5 minutes"

    def _score(self, s, rpc, ctx: tf.Context, l: Launch, clock: d.Clock) -> None:
        # The feed watches pools, not tokens. A new pool for a token that
        # already existed is not a launch: the model never saw one in training,
        # and its score would answer a question it was not built for
        # (DECISIONS.md, 2026-11-16, guard). One eth_getCode a day earlier.
        try:
            code = rpc.call("eth_getCode", [l.token, hex(chain_time.block_after(l.created_block, -86_400))])
            if isinstance(code, str) and len(code) > 2:
                l.status = "not scored: a new pool for a token that existed a day earlier, not a launch"
                return
        except Exception as e:  # noqa: BLE001 - an unanswered check does not block a real launch
            l.notes.append(f"old-token check failed: {type(e).__name__}")
        cand = {"token_address": l.token, "quote_address": l.quote, "dex": l.dex,
                "pair_address": None if l.dex == "uniswap-v4" else l.pool,
                "pool_id": l.pool if l.dex == "uniswap-v4" else None,
                "created_block": l.created_block,
                "created_ts": datetime.fromisoformat(l.launch_ts)}
        ds_ingest.seed_tokens(s, [cand], chain=CHAIN, as_of_ts=datetime.now(timezone.utc))
        s.execute(text("""
            insert into token_sample (token_address, chain, sampling_stratum, pool_key, dex,
                created_block, launch_ts, screened, swaps_by_cutoff, excluded_reason, added_at)
            values (:t, :c, 'live', :pk, :dex, :cb, :lt, true, :sb,
                    'live: product scoring, not research', :now)
            on conflict (token_address, chain) do nothing
        """), {"t": l.token, "c": CHAIN, "pk": l.pool, "dex": l.dex, "cb": l.created_block,
               "lt": cand["created_ts"], "sb": l.swaps_by_cutoff,
               "now": datetime.now(timezone.utc)})
        s.commit()
        try:
            chain_ingest.backfill_token(
                s, rpc, rpc.budget, chain=CHAIN, token_address=l.token, quote_address=l.quote,
                start_block=l.created_block, pair_address=cand["pair_address"],
                pool_id=cand["pool_id"], quote_decimals=6 if l.quote in STABLES else 18,
                end_block=d.cutoff_block(l.created_block))
            s.commit()
        except Exception as e:  # noqa: BLE001
            s.rollback()
            l.status = "not scored: could not read the first 5 minutes"
            l.notes.append(f"{type(e).__name__}: {str(e)[:120]}")
            return
        row = tf.token_row(s, ctx, token=l.token)
        if row is None:
            l.status = "not scored: no pool row"
            return
        # The screen counted Swap events in the pool, but the backfill, which
        # decodes a swap from the token's own transfers, found none: the pool
        # settles trades without ERC-20 transfers (hook or claim accounting
        # the training data never contained). An all-zero feature row would
        # score as a quiet launch; the honest answer is no score.
        if not row.get("t_swaps") and (l.swaps_by_cutoff or 0) > 0:
            l.status = "not scored: trades settled without token transfers"
            l.notes.append(f"screen saw {l.swaps_by_cutoff} swaps; none decodable from transfers")
            return
        l.launch_type = "launchpad" if row["r_mint_in_window"] else "self-deployed"
        l.buyers_by_cutoff = int(row["t_unique_buyers"])
        l.run_up_by_cutoff = float(2.718281828 ** row["t_log_price_drift"])
        if row["t_reserve_vs_peak"] <= d.RESERVE_FLOOR:
            l.status = "not scored: liquidity already pulled by minute 5"
            return
        x = [[float(row.get(n, 0.0) or 0.0) for n in self.meta["features"]]]
        self._features[l.token] = {n: float(row.get(n, 0.0) or 0.0) for n in self.meta["features"]}
        l.risk = float(self.model.predict_proba(x)[0, 1])
        l.why = self.explainer.explain(self._features[l.token])
        l.status = "scored"
        l.scored_at = datetime.now(timezone.utc).isoformat()

    def _prune(self, clock: d.Clock) -> None:
        horizon = chain_time.block_after(clock.head, -KEEP_HOURS * 3600)
        with self._lock:
            for k in [k for k, v in self.launches.items() if v.created_block < horizon]:
                del self.launches[k]

    # ---- reads ------------------------------------------------------------

    def snapshot(self) -> dict:
        with self._lock:
            items = sorted((asdict(v) for v in self.launches.values()),
                           key=lambda v: -v["created_block"])
            return {"model": self.meta, "forward": self.forward,
                    "scanned_to_block": self.scanned_to,
                    "last_run": self.last_run, "last_error": self.last_error,
                    "launches": items}

    def token(self, address: str) -> dict | None:
        l = self.launches.get(address.lower())
        return asdict(l) if l else None
