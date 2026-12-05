"""The text layer for one token: website -> claims -> verdicts, cached.

Every outcome is a state with a sentence saying why, as for the model's own
scores (DECISIONS.md, "The model window rule for serving"):

    off          the layer has no key on this server
    no_website   DexScreener lists no website for the token
    no_text      the website gave no readable text (script-built, PDF, empty)
    unavailable  a source failed; the reason is given
    over_budget  today's ceiling of model calls is spent
    checked      claims were read and checked (the list may be empty)
"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable

import httpx

from ..api import market
from ..api.upstream import UpstreamError
from ..config import CONFIG, Config
from . import check
from .extract import ClaudeExtractor, ExtractError, Extractor, prompt_text, verify_quotes
from .fetch import FetchRefused, Reader

log = logging.getLogger("blocklens.text")

MIN_TEXT_CHARS = 200          # below this a page has nothing to read
ERROR_TTL_S = 300             # a failure is retried after five minutes


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class TextLayer:
    config: Config = CONFIG
    market_fn: Callable[[str], dict | None] = market.token_market
    goplus_fn: Callable[[str], dict | None] = market.goplus_record
    reader: Reader | None = None
    extractor: Extractor | None = None
    clock: Callable[[], float] = time.monotonic
    calls_today: int = 0
    _day: str = ""
    _cache: dict[str, tuple[float, dict]] = field(default_factory=dict)
    _locks: dict[str, threading.Lock] = field(default_factory=dict)
    _guard: threading.Lock = field(default_factory=threading.Lock)

    @property
    def enabled(self) -> bool:
        return self.config.text_enabled or self.extractor is not None

    def _out(self, a: str, state: str, reason: str, **kw) -> dict:
        return {"address": a, "provenance": "live", "state": state, "reason": reason,
                "pages": [], "truncated": False, "claims": [], "dropped": 0,
                "asOf": _now(), **kw}

    def _spend(self) -> bool:
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with self._guard:
            if day != self._day:
                self._day, self.calls_today = day, 0
            if self.calls_today >= self.config.text_max_calls_per_day:
                return False
            self.calls_today += 1
            return True

    def claims(self, a: str) -> dict:
        if not self.enabled:
            return self._out(a, "off", "The AI text layer is off on this server: it needs an "
                                       "Anthropic API key, and BlockLens otherwise runs keyless. "
                                       "Nothing else on this page depends on it.")
        hit = self._cache.get(a)
        if hit and hit[0] > self.clock():
            return hit[1]
        with self._guard:
            lock = self._locks.setdefault(a, threading.Lock())
        with lock:                         # one read per token at a time
            hit = self._cache.get(a)
            if hit and hit[0] > self.clock():
                return hit[1]
            out = self._run(a)
            if out["state"] != "over_budget":
                ttl = ERROR_TTL_S if out["state"] == "unavailable" else self.config.text_cache_ttl_s
                self._cache[a] = (self.clock() + ttl, out)
            return out

    def _run(self, a: str) -> dict:
        try:
            tok = self.market_fn(a)
        except UpstreamError as e:
            return self._out(a, "unavailable", f"DexScreener could not be reached ({e}), so the "
                                               "token's website is not known.")
        site_url = (tok or {}).get("website")
        if not site_url:
            return self._out(a, "no_website", "DexScreener lists no website for this token, so "
                                              "there is no project text to read.")
        reader = self.reader or Reader(self.config)
        try:
            site = reader.read(site_url)
        except (FetchRefused, httpx.HTTPError) as e:
            return self._out(a, "unavailable", f"The website could not be read: {e}.",
                             website=site_url)
        pages = [{"url": p.url, "chars": len(p.text)} for p in site.pages]
        if sum(len(p.text) for p in site.pages) < MIN_TEXT_CHARS:
            return self._out(a, "no_text", "The website has almost no readable text. It is "
                                           "probably built by scripts in the browser, which "
                                           "BlockLens does not run.", website=site_url, pages=pages)
        text, truncated = prompt_text(site.pages, self.config.text_max_chars)
        if not self._spend():
            return self._out(a, "over_budget", "Today's allowance of model reads is spent; it "
                                               "resets at midnight UTC.", website=site_url,
                             pages=pages, truncated=truncated)
        extractor = self.extractor or ClaudeExtractor(self.config)
        try:
            raw = extractor(text)
        except ExtractError as e:
            return self._out(a, "unavailable", f"The model could not read the page: {e}.",
                             website=site_url, pages=pages, truncated=truncated)
        claims, dropped = verify_quotes(raw, site.pages)
        try:
            facts = check.facts(self.goplus_fn(a))
            measured_ok = True
        except UpstreamError:
            facts, measured_ok = check.facts(None), False
        rows = [{"kind": c.kind, "stated": c.stated, "quote": c.quote, "source": c.source,
                 **check.judge(c, facts)} for c in claims]
        log.info("text layer %s: %d pages, %d claims, %d dropped", a, len(pages), len(rows), dropped)
        reason = (f"{len(rows)} claim{'s' if len(rows) != 1 else ''} read from the website and "
                  "checked against GoPlus by fixed rules." if rows else
                  "The website makes none of the claims BlockLens can check against the chain.")
        if not measured_ok:
            reason += " GoPlus could not be reached, so no claim could be checked."
        return self._out(a, "checked", reason, website=site_url, pages=pages,
                         truncated=truncated, claims=rows, dropped=dropped,
                         model=getattr(extractor, "config", self.config).text_model)


LAYER = TextLayer()
