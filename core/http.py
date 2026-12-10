from __future__ import annotations

import ipaddress
import json
import socket
from dataclasses import dataclass
from urllib.parse import urlencode, urljoin, urlsplit, urlunsplit

import urllib3
from urllib3.exceptions import HTTPError as Urllib3HTTPError
from urllib3.exceptions import TimeoutError as Urllib3TimeoutError

from .config import CONFIG
from .errors import APIError

CHUNK = 32 * 1024
BLOCKED_NETWORKS = tuple(
    ipaddress.ip_network(n)
    for n in (
        "0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8",
        "169.254.0.0/16", "172.16.0.0/12", "192.0.0.0/24", "192.0.2.0/24",
        "192.168.0.0/16", "198.18.0.0/15", "198.51.100.0/24", "203.0.113.0/24",
        "224.0.0.0/4", "240.0.0.0/4", "::/128", "::1/128", "fc00::/7",
        "fe80::/10", "ff00::/8", "2001:db8::/32",
    )
)
BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".home.arpa", ".test", ".invalid")
REDIRECT_STATUS = {301, 302, 303, 307, 308}


@dataclass
class FetchResult:
    status: int
    final_url: str
    headers: dict[str, str]
    body: bytes
    content_type: str

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300


def is_public_ip(value: str) -> bool:
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return not any(ip in net for net in BLOCKED_NETWORKS)


def parse_url(raw: str):
    if not isinstance(raw, str) or not raw.strip():
        raise APIError(400, "invalid_url", "A URL is required.")
    parts = urlsplit(raw.strip())
    if parts.scheme.lower() not in {"http", "https"}:
        raise APIError(400, "invalid_url", "Only http and https URLs are allowed.")
    if not parts.hostname:
        raise APIError(400, "invalid_url", "URL has no hostname.")
    if parts.username or parts.password:
        raise APIError(400, "invalid_url", "URL credentials are not allowed.")
    try:
        port = parts.port or (443 if parts.scheme.lower() == "https" else 80)
    except ValueError:
        raise APIError(400, "invalid_url", "Invalid port.") from None
    if not 1 <= port <= 65535:
        raise APIError(400, "invalid_url", "Invalid port.")
    host = parts.hostname.lower().rstrip(".")
    if not host or host.endswith(BLOCKED_SUFFIXES) or host == "localhost":
        raise APIError(403, "blocked_url", "This host is not allowed.")
    return parts, host, port


def resolve_host(host: str, port: int) -> str:
    try:
        infos = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
    except socket.gaierror:
        raise APIError(400, "dns_error", "Hostname could not be resolved.") from None
    addresses = []
    for info in infos:
        ip = info[4][0]
        if not is_public_ip(ip):
            raise APIError(403, "blocked_url", "Host resolves to a private or reserved address.")
        addresses.append(ip)
    if not addresses:
        raise APIError(400, "dns_error", "Hostname could not be resolved.")
    return next((ip for ip in addresses if ":" not in ip), addresses[0])


def _target(parts, ip: str, port: int) -> str:
    netloc = f"[{ip}]" if ":" in ip else ip
    if (parts.scheme.lower(), port) not in {("http", 80), ("https", 443)}:
        netloc += f":{port}"
    return urlunsplit((parts.scheme.lower(), netloc, parts.path or "/", parts.query, ""))


def _pool(host: str, secure: bool) -> urllib3.PoolManager:
    kw = {}
    if secure:
        kw["assert_hostname"] = host
    return urllib3.PoolManager(
        num_pools=1,
        maxsize=1,
        block=False,
        cert_reqs="CERT_REQUIRED",
        timeout=urllib3.Timeout(total=CONFIG.request_timeout, connect=CONFIG.connect_timeout),
        retries=False,
        **kw,
    )


def fetch(
    url: str,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body=None,
    max_bytes: int | None = None,
    read_body: bool = True,
) -> FetchResult:
    limit = CONFIG.max_download_bytes if max_bytes is None else min(max_bytes, CONFIG.max_download_bytes)
    parts, host, port = parse_url(url)
    ip = resolve_host(host, port)
    secure = parts.scheme.lower() == "https"
    hdrs = {"Accept-Encoding": "identity", "User-Agent": "SAPI/1.0"}
    host_header = parts.hostname
    if parts.port:
        host_header = f"{host_header}:{parts.port}"
    hdrs["Host"] = host_header
    if headers:
        hdrs.update(headers)
    pool = _pool(host, secure)
    try:
        resp = pool.request(
            method, _target(parts, ip, port), headers=hdrs, body=body,
            preload_content=False, redirect=False, decode_content=False,
        )
        try:
            declared = resp.headers.get("Content-Length")
            if read_body and declared and declared.isdigit() and int(declared) > limit:
                raise APIError(413, "payload_too_large", "Upstream response is too large.")
            data = bytearray()
            if read_body:
                while len(data) < limit:
                    chunk = resp.read(min(CHUNK, limit - len(data)), decode_content=True)
                    if not chunk:
                        break
                    data.extend(chunk)
                else:
                    raise APIError(413, "payload_too_large", "Upstream response is too large.")
            return FetchResult(
                status=resp.status,
                final_url=url,
                headers={k.lower(): v for k, v in resp.headers.items()},
                body=bytes(data),
                content_type=resp.headers.get("Content-Type", "").split(";", 1)[0].strip().lower(),
            )
        finally:
            resp.close()
    except APIError:
        raise
    except (Urllib3HTTPError, Urllib3TimeoutError, OSError, ValueError):
        raise APIError(502, "upstream_error", "Could not reach the upstream server.") from None
    finally:
        pool.clear()


def fetch_follow(url: str, method: str = "GET", max_bytes: int | None = None,
                 headers: dict[str, str] | None = None,
                 read_body: bool = True) -> tuple[FetchResult, list[str]]:
    chain: list[str] = []
    current = url
    for _ in range(CONFIG.max_redirects + 1):
        result = fetch(current, method=method, headers=headers, max_bytes=max_bytes,
                       read_body=read_body and method != "HEAD")
        chain.append(current)
        location = result.headers.get("location")
        if result.status not in REDIRECT_STATUS or not location:
            return result, chain
        current = urljoin(current, location)
        if method in {"POST", "PUT", "PATCH"} and result.status in {301, 302, 303}:
            method = "GET"
    raise APIError(400, "too_many_redirects", "Too many redirects.")


def fetch_bytes(url: str, max_bytes: int | None = None) -> bytes:
    result, _ = fetch_follow(url, max_bytes=max_bytes)
    if not result.ok:
        raise APIError(502, "upstream_error", f"Upstream returned HTTP {result.status}.")
    if not result.body:
        raise APIError(502, "upstream_error", "Upstream returned an empty response.")
    return result.body


def fetch_json(url: str, params: dict | None = None, method: str = "GET") -> dict:
    target = url + (("&" if "?" in url else "?") + urlencode(params) if params else "")
    result, _ = fetch_follow(target, method=method)
    if not result.ok:
        raise APIError(502, "upstream_error", f"Upstream returned HTTP {result.status}.")
    try:
        payload = json.loads(result.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise APIError(502, "upstream_error", "Upstream returned invalid JSON.") from None
    if "error" in payload:
        raise APIError(502, "upstream_error", "Upstream API returned an error.")
    return payload
