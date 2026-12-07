"""A project's website as plain text, read safely.

The URL comes from DexScreener, which takes it from whoever listed the
token: it is untrusted. So the server never follows it blindly:

* http(s) on ports 80 and 443 only;
* a host that resolves to a private, loopback, link-local or otherwise
  non-public address is refused, and that is checked again on every
  redirect (at most `MAX_REDIRECTS`), so a public page cannot bounce the
  server onto an internal one;
* at most `page_bytes` are read from any page, and only HTML is parsed.

Resolution happens before the request, so a host that changes its DNS
answer between the check and the connection is not caught. The guard is
for steering by a listing, not for an attacker who controls DNS timing.
"""
from __future__ import annotations

import ipaddress
import re
import socket
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Callable
from urllib.parse import urljoin, urlsplit

import httpx

from ..config import CONFIG, Config

MAX_REDIRECTS = 3
# At most this many pages beyond the home page, on the same site.
MAX_SUBPAGES = 2
SUBPAGE_HINT = re.compile(r"tokenomic|whitepaper|litepaper|docs|token-?info", re.I)
SKIP_TAGS = {"script", "style", "noscript", "svg", "template", "iframe", "head"}
BLOCK_TAGS = {"p", "div", "li", "br", "tr", "h1", "h2", "h3", "h4", "h5", "h6",
              "section", "article", "header", "footer", "td", "th", "dd", "dt"}


class FetchRefused(ValueError):
    """The URL is not one the server will read."""


Resolver = Callable[[str], list[str]]


def _resolve(host: str) -> list[str]:
    return list({ai[4][0] for ai in socket.getaddrinfo(host, None)})


def check_url(url: str, resolve: Resolver = _resolve) -> str:
    """Return the URL if it is safe to read, else raise FetchRefused."""
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https"):
        raise FetchRefused(f"scheme {parts.scheme or 'none'!r} is not read")
    if not parts.hostname:
        raise FetchRefused("no host")
    if parts.port not in (None, 80, 443):
        raise FetchRefused(f"port {parts.port} is not read")
    if parts.username or parts.password:
        raise FetchRefused("credentials in the URL")
    try:
        addrs = resolve(parts.hostname)
    except OSError as e:
        raise FetchRefused(f"host does not resolve: {e}") from e
    if not addrs:
        raise FetchRefused("host does not resolve")
    for a in addrs:
        ip = ipaddress.ip_address(a.split("%")[0])
        if not ip.is_global or ip.is_multicast:
            raise FetchRefused(f"host resolves to a non-public address ({ip})")
    return url.strip()


class _Text(HTMLParser):
    """Visible text and links; scripts, styles and the head are skipped."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.links: list[tuple[str, str]] = []   # (href, anchor text)
        self._skip = 0
        self._href: str | None = None
        self._anchor: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self._skip += 1
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._anchor = []

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS and self._skip:
            self._skip -= 1
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")
        if tag == "a" and self._href:
            self.links.append((self._href, " ".join(self._anchor)))
            self._href = None

    def handle_data(self, data):
        if self._skip:
            return
        self.parts.append(data)
        if self._href is not None:
            self._anchor.append(data.strip())


def html_to_text(html: str) -> tuple[str, list[tuple[str, str]]]:
    """Visible text, with runs of spaces collapsed and blank lines dropped,
    and the page's links."""
    p = _Text()
    p.feed(html)
    p.close()
    lines = (re.sub(r"[ \t\r\f\v ]+", " ", ln).strip() for ln in "".join(p.parts).split("\n"))
    return "\n".join(ln for ln in lines if ln), p.links


@dataclass
class Page:
    url: str
    text: str


@dataclass
class Site:
    url: str
    pages: list[Page] = field(default_factory=list)
    # why a page that was tried gave nothing, for the record
    skipped: list[str] = field(default_factory=list)


@dataclass
class Reader:
    config: Config = CONFIG
    resolve: Resolver = _resolve
    client: httpx.Client | None = None

    def __post_init__(self) -> None:
        if self.client is None:
            self.client = httpx.Client(
                timeout=self.config.text_fetch_timeout_s, follow_redirects=False,
                headers={"User-Agent": "BlockLens/0.3 (FYP research; reads public token pages)",
                         "Accept": "text/html,application/xhtml+xml"})

    def _get(self, url: str) -> tuple[str, str]:
        """(final URL, HTML), following at most MAX_REDIRECTS, each checked."""
        for _ in range(MAX_REDIRECTS + 1):
            check_url(url, self.resolve)
            with self.client.stream("GET", url) as r:
                if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
                    url = urljoin(url, r.headers["location"])
                    continue
                if r.status_code >= 400:
                    raise FetchRefused(f"HTTP {r.status_code}")
                ctype = r.headers.get("content-type", "").lower()
                if "html" not in ctype and "text/plain" not in ctype:
                    raise FetchRefused(f"not HTML ({ctype.split(';')[0] or 'no content type'})")
                body = bytearray()
                for chunk in r.iter_bytes():
                    body += chunk
                    if len(body) >= self.config.text_page_bytes:
                        break
                enc = r.encoding or "utf-8"
                return url, bytes(body[: self.config.text_page_bytes]).decode(enc, errors="replace")
        raise FetchRefused("too many redirects")

    def read(self, url: str) -> Site:
        """The home page and up to MAX_SUBPAGES tokenomics/docs pages on the
        same host. A failed home page raises; a failed subpage is skipped."""
        site = Site(url=url)
        final, html = self._get(url)
        text, links = html_to_text(html)
        site.pages.append(Page(final, text))
        host = urlsplit(final).hostname
        seen = {final.split("#")[0]}
        tries = 0
        for href, anchor in links:
            if len(site.pages) > MAX_SUBPAGES or tries >= 2 * MAX_SUBPAGES:
                break
            nxt = urljoin(final, href).split("#")[0]
            if nxt in seen or urlsplit(nxt).hostname != host:
                continue
            if not (SUBPAGE_HINT.search(nxt) or SUBPAGE_HINT.search(anchor or "")):
                continue
            seen.add(nxt)
            tries += 1
            try:
                u, h = self._get(nxt)
                site.pages.append(Page(u, html_to_text(h)[0]))
            except (FetchRefused, httpx.HTTPError) as e:
                site.skipped.append(f"{nxt}: {e}")
        return site
