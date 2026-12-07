"""The scorer after an outage (DECISIONS.md, 2026-12-05).

* Due launches are worked newest first, so a launch due now never queues
  behind a backlog.
* A tick does a bounded slice of work, and always at least one chunk.
* A launch whose six-hour mark has passed is recorded as missed, never
  scored: its outcome already exists, so a score could not count.
* Each chunk is recorded as soon as it is done.
* A log endpoint a moment behind the chain tip is asked again, not failed.
* After a restart the forward record is published before any chain work.
"""
from __future__ import annotations

from contextlib import contextmanager, nullcontext
from datetime import datetime, timedelta, timezone

import pytest

from blocklens import chain_time
from blocklens.ingest import sources
from blocklens.ingest.budget import Budget
from blocklens.ingest.sources import Endpoint, PooledRpcSource
from blocklens.live import scorer as sc
from blocklens.live.scorer import MISSED, WAITING, Launch, Scorer, newest_first, past_six_hours

NOW = datetime(2026, 12, 5, 9, 0, tzinfo=timezone.utc)


def launch_at(when: datetime, n: int = 0) -> Launch:
    block = chain_time.block_at(when.timestamp())
    return Launch(token=f"0x{n:040x}", pool=f"0x{n + 1:040x}", dex="uniswap-v4",
                  quote="0x" + "00" * 20, created_block=block, launch_ts=when.isoformat())


def bare_scorer() -> Scorer:
    s = Scorer.__new__(Scorer)          # no model file, no database
    s._features = {}
    s.meta = {"version": "test"}
    return s


def test_newest_launch_goes_first():
    old, mid, new = (launch_at(NOW - timedelta(minutes=m), i) for i, m in enumerate((300, 60, 6)))
    assert newest_first([old, new, mid]) == [new, mid, old]


def test_six_hour_mark_is_the_boundary():
    l = launch_at(NOW - timedelta(hours=6))
    launched = chain_time.dt_of(l.created_block)
    assert not past_six_hours(l, launched + timedelta(hours=6) - timedelta(seconds=1))
    assert past_six_hours(l, launched + timedelta(hours=6))


def test_a_tick_stops_when_its_time_is_spent_but_always_does_one_chunk(monkeypatch):
    clock = {"t": 0.0}
    monkeypatch.setattr(sc.time, "monotonic", lambda: clock["t"])
    s, seen = bare_scorer(), []

    def slow(rpc, c, chunk):            # each chunk takes 30 s
        seen.append(len(chunk))
        clock["t"] += 30
    s._process = slow
    due = [launch_at(NOW, i) for i in range(100)]
    assert s._work(None, None, due) == 100 - 2 * sc.CHUNK      # 30 s < 45 s, then 60 s
    assert seen == [sc.CHUNK, sc.CHUNK]

    seen.clear()
    clock["t"] = 0.0

    def very_slow(rpc, c, chunk):
        seen.append(len(chunk))
        clock["t"] += 500
    s._process = very_slow
    assert s._work(None, None, due) == 100 - sc.CHUNK
    assert seen == [sc.CHUNK]

    s._process = lambda rpc, c, chunk: seen.append(len(chunk))  # no time passes
    seen.clear()
    assert s._work(None, None, due[:45]) == 0
    assert seen == [20, 20, 5]


def test_a_launch_past_six_hours_is_recorded_missed_and_never_scored(monkeypatch):
    fresh = launch_at(NOW - timedelta(minutes=7), 1)
    stale = launch_at(NOW - timedelta(hours=6, minutes=1), 2)
    recorded, scored, screened = [], [], []

    class FakeSession:
        def commit(self):
            recorded.append("commit")

    @contextmanager
    def fake_session():
        yield FakeSession()

    class FakeNow(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW

    monkeypatch.setattr(sc, "datetime", FakeNow)
    monkeypatch.setattr(sc, "session_factory", lambda: fake_session)
    monkeypatch.setattr(sc.resolver, "reserve_at", lambda *a, **k: 1.0)
    monkeypatch.setattr(sc.resolver, "record",
                        lambda s, *, launch, features, reserve_cutoff, **k:
                        recorded.append((launch.token, launch.status, features, reserve_cutoff)))

    s = bare_scorer()
    s._context = lambda sess: None
    s.notifier = type("N", (), {"should_alert": lambda self, l: False})()
    s._screen = lambda rpc, live: screened.extend(l.token for l in live)

    def score(sess, rpc, ctx, l, clock):
        scored.append(l.token)
        l.status = "scored"
        s._features[l.token] = {"f": 1.0}
    s._score = score

    s._process(None, None, [fresh, stale])
    assert stale.status == MISSED and fresh.status == "scored"
    assert screened == [fresh.token] and scored == [fresh.token]
    assert (stale.token, MISSED, None, None) in recorded
    assert (fresh.token, "scored", {"f": 1.0}, 1.0) in recorded
    assert recorded[-1] == "commit"           # written as soon as the chunk is done


def test_a_launch_still_waiting_after_its_chunk_is_not_recorded(monkeypatch):
    l = launch_at(NOW - timedelta(minutes=7), 3)
    recorded = []

    @contextmanager
    def fake_session():
        yield type("S", (), {"commit": lambda self: None})()

    monkeypatch.setattr(sc, "session_factory", lambda: fake_session)
    monkeypatch.setattr(sc.resolver, "record", lambda *a, **k: recorded.append(k["launch"].token))
    monkeypatch.setattr(sc, "past_six_hours", lambda l, now: False)
    s = bare_scorer()
    s._context = lambda sess: None
    s.notifier = type("N", (), {"should_alert": lambda self, l: False})()
    s._screen = lambda rpc, live: None
    s._score = lambda *a: None                  # leaves it waiting
    s._process(None, None, [l])
    assert l.status == WAITING and recorded == []


def test_a_log_endpoint_behind_the_tip_is_asked_again(monkeypatch):
    monkeypatch.setattr(sources, "TIP_LAG_SECONDS", 0.01)
    rpc = PooledRpcSource(Budget(max_calls=100),
                          pool=[Endpoint("http://logs", batch=1, logs=True, interval=0.0)])
    answers = iter([{"error": {"code": -32000, "message": "from block is greater than latest block"}},
                    {"result": [{"address": "0xabc"}]}])
    monkeypatch.setattr(rpc, "_post", lambda e, body: next(answers))
    assert rpc.get_logs(from_block=10, to_block=20) == [{"address": "0xabc"}]


def test_forward_record_is_published_even_when_the_chain_is_unreachable(monkeypatch):
    """After a restart the forward record comes from the database at once;
    it does not wait for (or depend on) a resolver pass over the chain."""
    s = bare_scorer()
    s.forward = None
    monkeypatch.setattr(sc, "session_factory", lambda: (lambda: nullcontext("db")))
    monkeypatch.setattr(sc.resolver, "scoreboard", lambda db: {"resolved": 7})
    monkeypatch.setattr(sc.resolver, "paper_agent", lambda db: {"policies": {}})

    class DeadChain:
        def __init__(self, budget):
            pass

        def block_number(self):
            raise RuntimeError("chain unreachable")
    monkeypatch.setattr(sc, "PooledRpcSource", DeadChain)

    with pytest.raises(RuntimeError):
        s.resolver_pass()
    assert s.forward == {"resolved": 7, "paper_agent": {"policies": {}}}
