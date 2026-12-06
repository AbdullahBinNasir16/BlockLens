"""Category landscape, block 1: read name() and symbol() for launches.

    python -m scripts.category_fetch            # resolved launches only
    python -m scripts.category_fetch --all      # every scored launch (for the hype series)

JSON-RPC batches of plain `eth_call`s, one thread per pooled keyless
endpoint, each at that endpoint's batch size and request interval. (Multicall3 was the plan, but on 2026-12-06 all four pooled
endpoints return no code at 0xcA11bde0...CA11, so it is not used.) Writes
`token_metadata` (chain, token, name, symbol, status, fetched_at). Resumable:
tokens already in the table are skipped. Tokens are taken in a fixed hashed
order, so any partial result is a uniform sample, not the oldest launches.
Progress goes to stdout and `reports/category_fetch.log`.
"""
from __future__ import annotations

import argparse
import queue
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from sqlalchemy import text

from blocklens.store.db import session_factory

MULTICALL3 = "0xcA11bde05977b3631167028862bE2a0173A1CA11"
AGG3 = "82ad56cb"
NAME, SYMBOL = "06fdde03", "95d89b41"
PER_MULTICALL = 60          # tokens per eth_call (120 sub-calls)
PER_BATCH = 4               # eth_calls per JSON-RPC batch
LOCK = threading.Lock()
# (url, calls per request, seconds between requests). Measured 2026-12-06 with
# 50-call batches: publicnode and blastapi answer all 50 in ~0.5-0.7 s;
# mainnet.base.org answers 17 of 50; drpc refuses batches. Used here only;
# the shared ingest pool is unchanged.
ENDPOINTS = [("https://base-rpc.publicnode.com", 40, 0.6), ("https://base-rpc.publicnode.com", 40, 0.6),
             ("https://base-mainnet.public.blastapi.io", 25, 0.8), ("https://mainnet.base.org", 8, 1.0)]
LOG = Path(__file__).resolve().parents[1] / "reports" / "category_fetch.log"


def w(n: int) -> str:
    return f"{n:064x}"


def encode(tokens: list[str]) -> str:
    calls = [(t, sel) for t in tokens for sel in (NAME, SYMBOL)]
    n, size = len(calls), 5 * 32           # each Call3 tuple: target, flag, offset, len, data(4 bytes padded)
    out = [w(0x20), w(n)] + [w(32 * n + i * size) for i in range(n)]
    for t, sel in calls:
        out += [t.lower().replace("0x", "").rjust(64, "0"), w(1), w(0x60), w(4), sel.ljust(64, "0")]
    return "0x" + AGG3 + "".join(out)


def text_of(b: bytes) -> str | None:
    if len(b) >= 64:
        try:
            off = int.from_bytes(b[:32], "big")
            ln = int.from_bytes(b[off:off + 32], "big")
            if off + 32 + ln <= len(b) and ln < 1024:
                s = b[off + 32: off + 32 + ln]
                return s.decode("utf8", "replace").replace("\x00", "").strip() or None
        except Exception:
            pass
    if len(b) == 32:                       # bytes32 name (old-style tokens)
        return b.rstrip(b"\x00").decode("utf8", "replace").replace("\x00", "").strip() or None
    return None


def decode(hexdata: str, n: int) -> list[str | None]:
    b = bytes.fromhex(hexdata[2:])
    base = int.from_bytes(b[:32], "big")
    count = int.from_bytes(b[base:base + 32], "big")
    assert count == n, (count, n)
    head = base + 32
    vals = []
    for i in range(n):
        t = head + int.from_bytes(b[head + 32 * i: head + 32 * i + 32], "big")
        ok = int.from_bytes(b[t:t + 32], "big")
        boff = t + int.from_bytes(b[t + 32:t + 64], "big")
        ln = int.from_bytes(b[boff:boff + 32], "big")
        vals.append(text_of(b[boff + 32: boff + 32 + ln]) if ok else None)
    return vals


def log(msg: str) -> None:
    line = f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} {msg}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf8") as f:
        f.write(line + "\n")


def todo(s, everything: bool) -> list[str]:
    where = "" if everything else "and p.resolved_6h_at is not null"
    return s.execute(text(f"""
        select p.token_address from live_prediction p
        left join token_metadata m on m.chain = p.chain and m.token_address = p.token_address
        where p.chain = 'base' and m.token_address is null {where}
        order by md5(p.token_address)""")).scalars().all()


def save(s, rows: list[tuple[str, str | None, str | None]]) -> None:
    now = datetime.now(timezone.utc)
    s.execute(text("""insert into token_metadata (chain, token_address, name, symbol, status, fetched_at)
                      values ('base', :t, :n, :y, :st, :at) on conflict do nothing"""),
              [{"t": t, "n": n, "y": y, "at": now,
                "st": "ok" if n and y else ("partial" if n or y else "failed")} for t, n, y in rows])
    s.commit()


def worker(url: str, batch: int, interval: float, jobs: "queue.Queue", stats: dict) -> None:
    """One thread per endpoint: post batches of `batch` eth_calls, one request per `interval`."""
    client = httpx.Client(timeout=30)
    with session_factory()() as s:
        while True:
            try:
                chunk = jobs.get_nowait()
            except queue.Empty:
                return
            calls = [(t, sel) for t in chunk for sel in (NAME, SYMBOL)]
            out: list = [None] * len(calls)
            for i in range(0, len(calls), batch):
                body = [{"jsonrpc": "2.0", "id": k, "method": "eth_call",
                         "params": [{"to": t, "data": "0x" + sel}, "latest"]} for k, (t, sel) in enumerate(calls[i:i + batch])]
                for attempt in range(4):
                    t0 = time.monotonic()
                    try:
                        r = client.post(url, json=body)
                        res = r.json() if r.status_code == 200 else None
                    except Exception:
                        res = None
                    if isinstance(res, list):
                        for x in res:
                            v = x.get("result") if isinstance(x, dict) else None
                            if isinstance(v, str) and len(v) > 2 and isinstance(x.get("id"), int):
                                out[i + x["id"]] = text_of(bytes.fromhex(v[2:]))
                        break
                    time.sleep(min(30, 3 * (attempt + 1)))
                time.sleep(max(0.0, interval - (time.monotonic() - t0)))
            save(s, [(t, out[2 * k], out[2 * k + 1]) for k, t in enumerate(chunk)])
            with LOCK:
                stats["done"] += len(chunk)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    with session_factory()() as s:
        q = todo(s, a.all)
    log(f"start: {len(q)} tokens to fetch (all={a.all})")
    jobs: queue.Queue = queue.Queue()
    for i in range(0, len(q), 50):
        jobs.put(q[i:i + 50])
    stats = {"done": 0}
    threads = [threading.Thread(target=worker, args=(u, b, iv, jobs, stats), daemon=True)
               for u, b, iv in ENDPOINTS]
    t0 = time.monotonic()
    for t in threads:
        t.start()
    while any(t.is_alive() for t in threads):
        time.sleep(60)
        el, d = time.monotonic() - t0, stats["done"]
        log(f"{d}/{len(q)} fetched, {el:.0f}s" + (f", eta {el / d * (len(q) - d):.0f}s" if d else ""))
    log("done")


if __name__ == "__main__":
    main()
