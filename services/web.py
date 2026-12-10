from __future__ import annotations

from html.parser import HTMLParser

import dns.exception
import dns.resolver

from core.cache import cache
from core.config import CONFIG
from core.errors import APIError
from core.http import fetch_follow, parse_url
from core.validation import domain_param

HTML_LIMIT = 2 * 1024 * 1024


class MetaParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.title = ""
        self._title = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta":
            key = (attrs.get("property") or attrs.get("name") or "").lower()
            if key and attrs.get("content"):
                self.meta.setdefault(key, attrs["content"].strip())
        elif tag == "title":
            self._title = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._title = False

    def handle_data(self, data):
        if self._title:
            self.title += data.strip()


def og(url: str) -> dict:
    parse_url(url)
    key = f"og:{url}"
    hit = cache.get(key)
    if hit is not None:
        return hit
    result, chain = fetch_follow(url, max_bytes=HTML_LIMIT)
    if not result.ok:
        raise APIError(502, "upstream_error", f"Upstream returned HTTP {result.status}.")
    parser = MetaParser()
    try:
        parser.feed(result.body.decode("utf-8", "replace"))
    except Exception:
        pass
    m = parser.meta
    data = {
        "url": chain[-1],
        "status": result.status,
        "title": m.get("og:title") or parser.title or None,
        "description": m.get("og:description") or m.get("description") or None,
        "image": m.get("og:image") or m.get("twitter:image") or None,
        "site_name": m.get("og:site_name") or None,
        "theme_color": m.get("theme-color") or None,
    }
    cache.set(key, data, size=len(result.body))
    return data


def domain(domain_name: str) -> dict:
    host = domain_param(domain_name)
    answers: dict[str, list] = {"a": [], "aaaa": [], "mx": [], "txt": []}
    for rrtype, field in (("A", "a"), ("AAAA", "aaaa")):
        try:
            answers[field] = [r.address for r in dns.resolver.resolve(host, rrtype, lifetime=2)]
        except (dns.exception.DNSException, OSError):
            pass
    try:
        answers["mx"] = sorted(
            ({"preference": r.preference, "exchange": str(r.exchange).rstrip(".")}
             for r in dns.resolver.resolve(host, "MX", lifetime=2)),
            key=lambda x: x["preference"],
        )
    except (dns.exception.DNSException, OSError):
        pass
    try:
        answers["txt"] = ["".join(s.decode("utf-8", "replace") for s in r.strings)
                          for r in dns.resolver.resolve(host, "TXT", lifetime=2)]
    except (dns.exception.DNSException, OSError):
        pass
    return {"domain": host, "reachable": bool(answers["a"] or answers["aaaa"]), **answers}


def _header_map(result) -> dict:
    return {
        key: result.headers.get(key)
        for key in ("server", "content-type", "content-length", "cache-control",
                    "etag", "last-modified", "expires", "location", "cf-cache-status")
    }


def headers(url: str) -> dict:
    parse_url(url)
    result, chain = fetch_follow(url, read_body=False)
    return {
        "url": url,
        "final_url": chain[-1],
        "status": result.status,
        "redirects": len(chain) - 1,
        "content_type": result.headers.get("content-type"),
        "headers": _header_map(result),
    }


def unshorten(url: str) -> dict:
    parse_url(url)
    result, chain = fetch_follow(url, read_body=False)
    return {
        "original_url": url,
        "final_url": chain[-1],
        "status": result.status,
        "redirects": len(chain) - 1,
        "chain": chain,
    }
