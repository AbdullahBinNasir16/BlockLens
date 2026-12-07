"""The AI text layer (DECISIONS.md, 2026-12-04): the website is read safely,
the model's claims survive only with a verbatim quote, verdicts come from
fixed rules, and every outcome is a stated state. No database, no network,
no model call: the extractor is a stand-in."""
from __future__ import annotations

import os
from dataclasses import replace
from types import SimpleNamespace

import httpx
import pytest

os.environ["BLOCKLENS_LIVE"] = "0"

from fastapi.testclient import TestClient  # noqa: E402

from blocklens.api import contract as C  # noqa: E402
from blocklens.api.routes import claims as claims_route  # noqa: E402
from blocklens.api.upstream import UpstreamError  # noqa: E402
from blocklens.config import CONFIG  # noqa: E402
from blocklens.text import check  # noqa: E402
from blocklens.text.extract import (SCHEMA, ClaudeExtractor, ExtractError, Claim,  # noqa: E402
                                    prompt_text, verify_quotes)
from blocklens.text.fetch import FetchRefused, Page, Reader, check_url, html_to_text  # noqa: E402
from blocklens.text.service import TextLayer  # noqa: E402

TOKEN = "0x" + "ab" * 20
PUBLIC = {"coin.example": ["93.184.216.34"], "other.example": ["93.184.216.35"],
          "evil.example": ["10.0.0.7"]}


def resolve(host: str) -> list[str]:
    if host not in PUBLIC:
        raise OSError("no such host")
    return PUBLIC[host]


HOME = """<html><head><title>COIN</title><script>var tax = "99% tax";</script></head><body>
<h1>COIN</h1><p>A community token on Base, built by people who were tired of launches that
disappear overnight. Join the community, read the docs, and decide for yourself.</p>
<p>Total supply: 1,000,000,000 COIN.</p>
<p>We have a 0/0 tax. Liquidity is   burned forever.</p>
<p>Contract ownership has been renounced.</p>
<a href="/tokenomics">Tokenomics</a> <a href="https://other.example/docs">Docs elsewhere</a>
<a href="/about">About</a>
<style>.x{content:"mint"}</style>
</body></html>"""
TOKENOMICS = "<html><body><p>No new tokens can ever be minted.</p></body></html>"


def site_client(routes: dict[str, httpx.Response]) -> httpx.Client:
    def handler(req: httpx.Request) -> httpx.Response:
        r = routes.get(str(req.url))
        if r is None:
            raise AssertionError(f"unrouted: {req.url}")
        return r
    return httpx.Client(transport=httpx.MockTransport(handler))


def html(body: str) -> httpx.Response:
    return httpx.Response(200, text=body, headers={"content-type": "text/html; charset=utf-8"})


def reader(routes) -> Reader:
    return Reader(config=CONFIG, resolve=resolve, client=site_client(routes))


# ---- reading the website safely ----------------------------------------------

@pytest.mark.parametrize("url,why", [
    ("file:///etc/passwd", "scheme"),
    ("ftp://coin.example/", "scheme"),
    ("http://coin.example:8080/", "port"),
    ("http://user:pw@coin.example/", "credentials"),
    ("http://evil.example/", "non-public"),
    ("http://nowhere.example/", "resolve"),
])
def test_unsafe_urls_are_refused(url, why):
    with pytest.raises(FetchRefused, match=why):
        check_url(url, resolve)


@pytest.mark.parametrize("ip", ["127.0.0.1", "10.1.2.3", "192.168.0.1", "169.254.169.254",
                                "::1", "fc00::1", "100.64.0.1", "0.0.0.0"])
def test_every_non_public_address_is_refused(ip):
    with pytest.raises(FetchRefused, match="non-public"):
        check_url("https://x.example/", lambda h: [ip])


def test_a_public_https_url_is_read():
    assert check_url("https://coin.example/path", resolve) == "https://coin.example/path"


def test_scripts_styles_and_head_are_not_text():
    text, links = html_to_text(HOME)
    assert "99% tax" not in text and "content" not in text   # script and style skipped
    assert text.count("COIN") == 2                             # h1 and supply line; <title> skipped
    assert "Liquidity is burned forever." in text        # runs of spaces collapsed
    assert ("/tokenomics", "Tokenomics") in links


def test_reader_follows_same_site_tokenomics_pages_only():
    site = reader({"https://coin.example/": html(HOME),
                   "https://coin.example/tokenomics": html(TOKENOMICS)}).read("https://coin.example/")
    assert [p.url for p in site.pages] == ["https://coin.example/", "https://coin.example/tokenomics"]
    assert "minted" in site.pages[1].text                 # /about and the other host are not read


def test_a_redirect_onto_a_private_host_is_refused():
    r = reader({"https://coin.example/": httpx.Response(302, headers={"location": "http://evil.example/admin"})})
    with pytest.raises(FetchRefused, match="non-public"):
        r.read("https://coin.example/")


def test_too_many_redirects_are_refused():
    loop = httpx.Response(302, headers={"location": "https://coin.example/"})
    with pytest.raises(FetchRefused, match="redirects"):
        reader({"https://coin.example/": loop}).read("https://coin.example/")


def test_non_html_is_not_parsed():
    pdf = httpx.Response(200, content=b"%PDF-1.7", headers={"content-type": "application/pdf"})
    with pytest.raises(FetchRefused, match="not HTML"):
        reader({"https://coin.example/": pdf}).read("https://coin.example/")


def test_a_page_is_read_only_up_to_the_byte_cap():
    big = "<p>" + "a" * 5000 + "</p>"
    r = Reader(config=replace(CONFIG, text_page_bytes=1000), resolve=resolve,
               client=site_client({"https://coin.example/": html(big)}))
    assert len(r.read("https://coin.example/").pages[0].text) < 1000


# ---- the model's claims need a verbatim quote ----------------------------------

PAGES = [Page("https://coin.example/", html_to_text(HOME)[0]),
         Page("https://coin.example/tokenomics", html_to_text(TOKENOMICS)[0])]


def test_quotes_must_be_on_the_page():
    raw = [
        {"kind": "total_supply", "stated": 1e9, "quote": "Total supply: 1,000,000,000 COIN."},
        # case, spacing and curly punctuation differences are tolerated...
        {"kind": "buy_tax", "stated": 0, "quote": "we have a 0/0  TAX"},
        {"kind": "no_mint", "stated": None, "quote": "No new tokens can ever be minted."},
        # ...a paraphrase is not
        {"kind": "sell_tax", "stated": 0, "quote": "There is no sell tax."},
        # nor a kind outside the list, nor an empty quote
        {"kind": "team_allocation", "stated": 5, "quote": "Total supply"},
        {"kind": "liquidity_locked", "stated": None, "quote": ""},
        # duplicates are kept once
        {"kind": "buy_tax", "stated": 0, "quote": "We have a 0/0 tax"},
    ]
    kept, dropped = verify_quotes(raw, PAGES)
    assert [c.kind for c in kept] == ["total_supply", "buy_tax", "no_mint"]
    assert dropped == 3
    assert kept[2].source == "https://coin.example/tokenomics"


def test_curly_quotes_on_the_page_match_straight_quotes_from_the_model():
    page = [Page("u", "Liquidity is “locked” for 1 year — forever")]
    kept, _ = verify_quotes([{"kind": "liquidity_locked", "stated": None,
                              "quote": 'Liquidity is "locked" for 1 year - forever'}], page)
    assert len(kept) == 1


def test_text_beyond_the_cap_is_cut_and_says_so():
    text, cut = prompt_text([Page("a", "x" * 30), Page("b", "y" * 30)], max_chars=40)
    assert cut and text.count("x") == 30 and text.count("y") == 10
    assert text.startswith("<website>") and text.endswith("</website>")
    assert prompt_text(PAGES, 40_000)[1] is False


# ---- verdicts by fixed rules ----------------------------------------------------

GOPLUS = {"total_supply": "1000000000", "buy_tax": "0", "sell_tax": "0.1",
          "is_mintable": "0", "owner_address": "0x0000000000000000000000000000000000000000",
          "can_take_back_ownership": "0",
          "lp_holders": [{"address": "0x000000000000000000000000000000000000dEaD", "percent": "0.6", "is_locked": 0},
                         {"address": "0x" + "12" * 20, "percent": "0.3", "is_locked": 1},
                         {"address": "0x" + "34" * 20, "percent": "0.1", "is_locked": 0}]}


def verdict(kind, stated, record=GOPLUS):
    return check.judge(Claim(kind, stated, "q", "u"), check.facts(record))


def test_facts_read_goplus_units():
    f = check.facts(GOPLUS)
    assert f["buy_tax_pct"] == 0 and f["sell_tax_pct"] == pytest.approx(10)
    assert f["lp_locked_pct"] == pytest.approx(90)        # 60% burned + 30% locked
    assert check.facts({"owner_address": ""})["owner"] is None   # "" is unknown, not renounced


@pytest.mark.parametrize("kind,stated,expected", [
    ("total_supply", 1_000_000_000, "matches"),
    ("total_supply", 1_009_000_000, "matches"),           # within 1%
    ("total_supply", 1_011_000_000, "contradicts"),
    ("buy_tax", 0, "matches"),
    ("buy_tax", 0.5, "matches"),                          # within 0.5 points
    ("sell_tax", 0, "contradicts"),                       # says 0, chain says 10
    ("sell_tax", 10, "matches"),
    ("liquidity_locked", None, "contradicts"),            # 90% < 95% when no percent is stated
    ("liquidity_locked", 90, "matches"),
    ("liquidity_locked", 100, "contradicts"),             # 90 < 100 - 5
    ("ownership_renounced", None, "matches"),
    ("no_mint", None, "matches"),
])
def test_rules(kind, stated, expected):
    assert verdict(kind, stated)["verdict"] == expected


def test_missing_measurements_cannot_be_checked_never_guessed():
    for kind, stated in [("total_supply", 1e9), ("buy_tax", 0), ("liquidity_locked", None),
                         ("ownership_renounced", None), ("no_mint", None)]:
        assert verdict(kind, stated, record={})["verdict"] == "cannot_check"


def test_ownership_that_can_be_taken_back_is_not_renounced():
    r = dict(GOPLUS, can_take_back_ownership="1")
    assert verdict("ownership_renounced", None, r)["verdict"] == "contradicts"
    r = dict(GOPLUS, owner_address="0x" + "56" * 20)
    out = verdict("ownership_renounced", None, r)
    assert out["verdict"] == "contradicts" and "0x5656" in out["measured"]


def test_a_mintable_token_contradicts_no_mint():
    assert verdict("no_mint", None, dict(GOPLUS, is_mintable="1"))["verdict"] == "contradicts"


def test_every_verdict_names_its_rule():
    for kind in ("total_supply", "buy_tax", "sell_tax", "liquidity_locked", "ownership_renounced", "no_mint"):
        assert verdict(kind, 1)["rule"]


# ---- the service: every outcome is a state with a reason --------------------------

RAW = [{"kind": "total_supply", "stated": 1e9, "quote": "Total supply: 1,000,000,000 COIN."},
       {"kind": "buy_tax", "stated": 0, "quote": "We have a 0/0 tax."},
       {"kind": "sell_tax", "stated": 0, "quote": "We have a 0/0 tax."},
       {"kind": "no_mint", "stated": None, "quote": "Minting is disabled forever."}]   # not on the page


class FakeExtractor:
    def __init__(self, raw=RAW, error=None):
        self.raw, self.error, self.calls, self.seen = raw, error, 0, ""

    def __call__(self, text):
        self.calls += 1
        self.seen = text
        if self.error:
            raise self.error
        return self.raw


def layer(*, website="https://coin.example/", extractor=None, goplus=GOPLUS, config=CONFIG,
          routes=None) -> TextLayer:
    def market_fn(a):
        return {"address": a, "website": website} if website else {"address": a}

    def goplus_fn(a):
        if isinstance(goplus, Exception):
            raise goplus
        return goplus
    return TextLayer(config=config, market_fn=market_fn, goplus_fn=goplus_fn,
                     reader=reader(routes or {"https://coin.example/": html(HOME),
                                              "https://coin.example/tokenomics": html(TOKENOMICS)}),
                     extractor=extractor)


def test_off_without_a_key():
    out = TextLayer(config=replace(CONFIG, anthropic_api_key="")).claims(TOKEN)
    assert out["state"] == "off" and "key" in out["reason"] and out["claims"] == []


def test_checked_claims_carry_quotes_verdicts_and_the_dropped_count():
    fx = FakeExtractor()
    out = layer(extractor=fx).claims(TOKEN)
    assert out["state"] == "checked"
    assert {c["kind"]: c["verdict"] for c in out["claims"]} == {
        "total_supply": "matches", "buy_tax": "matches", "sell_tax": "contradicts"}
    assert out["dropped"] == 1
    assert [p["url"] for p in out["pages"]] == ["https://coin.example/", "https://coin.example/tokenomics"]
    # the model is given the page text, fenced, and never a GoPlus figure
    assert "<website>" in fx.seen and "0.1" not in fx.seen and "lp_holders" not in fx.seen
    C.ClaimsResponse.model_validate(out)


def test_results_are_cached_so_the_model_is_called_once():
    fx = FakeExtractor()
    lay = layer(extractor=fx)
    lay.claims(TOKEN)
    lay.claims(TOKEN)
    assert fx.calls == 1


def test_no_website():
    out = layer(website=None, extractor=FakeExtractor()).claims(TOKEN)
    assert out["state"] == "no_website"


def test_a_script_built_site_has_no_text_and_spends_no_model_call():
    fx = FakeExtractor()
    out = layer(extractor=fx, routes={"https://coin.example/": html(
        "<html><body><div id=root></div><script src=app.js></script></body></html>")}).claims(TOKEN)
    assert out["state"] == "no_text" and fx.calls == 0


def test_a_refused_website_is_unavailable_with_the_reason():
    out = layer(website="http://evil.example/", extractor=FakeExtractor()).claims(TOKEN)
    assert out["state"] == "unavailable" and "non-public" in out["reason"]


def test_a_model_failure_is_unavailable_and_retried_later():
    lay = layer(extractor=FakeExtractor(error=ExtractError("the model declined to read this page")))
    out = lay.claims(TOKEN)
    assert out["state"] == "unavailable" and "declined" in out["reason"]


def test_the_daily_ceiling_holds_and_is_not_cached():
    fx = FakeExtractor()
    lay = layer(extractor=fx, config=replace(CONFIG, text_max_calls_per_day=0))
    assert lay.claims(TOKEN)["state"] == "over_budget"
    assert fx.calls == 0 and TOKEN not in lay._cache


def test_goplus_down_leaves_claims_unchecked_and_says_so():
    out = layer(extractor=FakeExtractor(), goplus=UpstreamError("goplus", "HTTP 500")).claims(TOKEN)
    assert out["state"] == "checked"
    assert {c["verdict"] for c in out["claims"]} == {"cannot_check"}
    assert "GoPlus could not be reached" in out["reason"]


def test_dexscreener_down_is_unavailable():
    def down(a):
        raise UpstreamError("dexscreener", "HTTP 503")
    lay = layer(extractor=FakeExtractor())
    lay.market_fn = down
    assert lay.claims(TOKEN)["state"] == "unavailable"


# ---- the route ---------------------------------------------------------------------

def test_route_answers_in_the_contract(monkeypatch):
    from blocklens.api.app import app
    monkeypatch.setattr(claims_route, "LAYER", layer(extractor=FakeExtractor()))
    r = TestClient(app).get(f"/api/claims/{TOKEN.upper().replace('0X', '0x')}")
    assert r.status_code == 200
    d = C.ClaimsResponse.model_validate(r.json())
    assert d.state.value == "checked" and len(d.claims) == 3


def test_route_rejects_a_bad_address():
    from blocklens.api.app import app
    assert TestClient(app).get("/api/claims/not-an-address").status_code in (400, 422)


# ---- the model call itself, against a stand-in client -------------------------------

class FakeMessages:
    def __init__(self, response):
        self.response, self.kwargs = response, None

    def create(self, **kw):
        self.kwargs = kw
        return self.response


def fake_client(stop="end_turn", text='{"claims": []}'):
    msg = SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type="text", text=text)])
    return SimpleNamespace(beta=SimpleNamespace(messages=FakeMessages(msg)))


def test_the_request_asks_for_schema_json_with_a_refusal_fallback():
    client = fake_client(text='{"claims": [{"kind": "no_mint", "stated": null, "quote": "x"}]}')
    out = ClaudeExtractor(config=CONFIG, client=client)("<website>x</website>")
    kw = client.beta.messages.kwargs
    assert out == [{"kind": "no_mint", "stated": None, "quote": "x"}]
    assert kw["model"] == CONFIG.text_model
    assert kw["output_config"]["format"] == {"type": "json_schema", "schema": SCHEMA}
    assert kw["fallbacks"] == "default" and "server-side-fallback-2026-07-01" in kw["betas"]
    assert "untrusted" in kw["system"]


@pytest.mark.parametrize("stop,match", [("refusal", "declined"), ("max_tokens", "cut off")])
def test_a_refusal_or_cut_off_answer_is_an_error_not_an_empty_list(stop, match):
    with pytest.raises(ExtractError, match=match):
        ClaudeExtractor(config=CONFIG, client=fake_client(stop=stop))("x")


def test_malformed_json_is_an_error():
    with pytest.raises(ExtractError, match="JSON"):
        ClaudeExtractor(config=CONFIG, client=fake_client(text="not json"))("x")
