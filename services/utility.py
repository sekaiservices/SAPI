from __future__ import annotations

import datetime as dt
import ipaddress
import math
import re
import uuid
from http import HTTPStatus
from urllib.parse import parse_qsl, urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from core.errors import APIError
from core.http import is_public_ip, parse_url

WORDS = re.compile(r"[^A-Za-z0-9]+")


def uuid_batch(count: int) -> dict:
    return {"count": count, "uuids": [str(uuid.uuid4()) for _ in range(count)]}


def url_info(value: str) -> dict:
    parts, host, port = parse_url(value)
    params: dict[str, list[str]] = {}
    for key, val in parse_qsl(parts.query, keep_blank_values=True):
        params.setdefault(key, []).append(val)
    return {
        "url": value.strip(),
        "scheme": parts.scheme.lower(),
        "host": host,
        "port": port,
        "path": parts.path or "/",
        "query": params,
        "fragment": parts.fragment or None,
        "file_name": parts.path.rsplit("/", 1)[-1] or None,
        "extension": parts.path.rsplit(".", 1)[-1].lower() if "." in parts.path.rsplit("/", 1)[-1] else None,
        "default_port": (parts.scheme.lower() == "https" and port == 443) or (parts.scheme.lower() == "http" and port == 80),
    }


def ip_info(value: str) -> dict:
    try:
        ip = ipaddress.ip_address(value.strip())
    except ValueError:
        raise APIError(400, "invalid_ip", "A valid IPv4 or IPv6 address is required.") from None
    return {
        "ip": str(ip),
        "version": ip.version,
        "public": is_public_ip(str(ip)),
        "type": "loopback" if ip.is_loopback else "private" if ip.is_private
                else "link_local" if ip.is_link_local else "multicast" if ip.is_multicast
                else "reserved" if ip.is_reserved else "unspecified" if ip.is_unspecified
                else "public",
        "reverse_pointer": ip.reverse_pointer,
        "integer": int(ip),
    }


def http_status(value: str) -> dict:
    try:
        status = HTTPStatus(int(value))
    except (ValueError, TypeError):
        matches = [s for s in HTTPStatus if value.lower() in s.name.lower().replace("_", " ")]
        if not matches:
            raise APIError(404, "status_not_found", "No matching HTTP status code.") from None
        return {
            "matches": [{"code": s.value, "phrase": s.phrase} for s in matches[:20]],
            "count": len(matches),
        }
    return {
        "code": status.value,
        "phrase": status.phrase,
        "description": status.description,
        "category": f"{status.value // 100}xx",
    }


def timestamp(value: str, tz_name: str | None) -> dict:
    moment = None
    if re.fullmatch(r"-?\d+", value):
        seconds = int(value)
        if len(value) >= 12:
            seconds /= 1000
        try:
            moment = dt.datetime.fromtimestamp(seconds, dt.timezone.utc)
        except (OverflowError, OSError, ValueError):
            raise APIError(400, "invalid_timestamp", "Timestamp is out of range.") from None
    else:
        try:
            moment = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            raise APIError(400, "invalid_timestamp", "Use Unix seconds/ms or an ISO-8601 timestamp.") from None
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=dt.timezone.utc)
    tz = dt.timezone.utc
    if tz_name:
        try:
            tz = ZoneInfo(tz_name)
        except ZoneInfoNotFoundError:
            raise APIError(400, "invalid_timezone", "Unknown IANA timezone.") from None
    return {
        "unix": int(moment.timestamp()),
        "unix_ms": int(moment.timestamp() * 1000),
        "utc": moment.astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
        "local": moment.astimezone(tz).isoformat(),
        "timezone": tz_name or "UTC",
    }


def now(tz_name: str | None) -> dict:
    tz = dt.timezone.utc
    if tz_name:
        try:
            tz = ZoneInfo(tz_name)
        except ZoneInfoNotFoundError:
            raise APIError(400, "invalid_timezone", "Unknown IANA timezone.") from None
    current = dt.datetime.now(dt.timezone.utc)
    return timestamp(current.isoformat(), tz_name)


def password_strength(value: str) -> dict:
    classes = sum(bool(re.search(pattern, value)) for pattern in
                  (r"[a-z]", r"[A-Z]", r"\d", r"[^A-Za-z0-9]"))
    pool = (26 if re.search(r"[a-z]", value) else 0) + (26 if re.search(r"[A-Z]", value) else 0) \
        + (10 if re.search(r"\d", value) else 0) + (33 if re.search(r"[^A-Za-z0-9]", value) else 0)
    entropy = round(len(value) * math.log2(pool), 1) if pool else 0.0
    score = "very weak" if len(value) < 8 or entropy < 30 else "weak" if entropy < 50 \
        else "reasonable" if entropy < 70 else "strong" if entropy < 100 else "very strong"
    return {
        "chars": len(value),
        "classes": classes,
        "entropy_bits": entropy,
        "score": score,
        "has_lower": bool(re.search(r"[a-z]", value)),
        "has_upper": bool(re.search(r"[A-Z]", value)),
        "has_digit": bool(re.search(r"\d", value)),
        "has_symbol": bool(re.search(r"[^A-Za-z0-9]", value)),
    }
