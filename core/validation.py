from __future__ import annotations

import colorsys
import datetime as dt
import ipaddress
import re
from urllib.parse import parse_qs, urlsplit

from flask import request

from .config import CONFIG
from .errors import APIError

VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
CHANNEL_ID = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
HEX = re.compile(r"^#?(?:[0-9a-f]{3}|[0-9a-f]{6})$", re.I)
RGB = re.compile(r"^(?:rgb\()?\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)?$", re.I)
HSL = re.compile(r"^(?:hsl\()?\s*(\d{1,3}(?:\.\d+)?)\s*,\s*(\d{1,3}(?:\.\d+)?)%?\s*,\s*(\d{1,3}(?:\.\d+)?)%?\s*\)?$", re.I)
DOMAIN = re.compile(r"^(?=.{1,253}$)[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$", re.I)


def json_body() -> dict:
    if request.content_length and request.content_length > CONFIG.max_json_bytes:
        raise APIError(413, "payload_too_large", "Request body is too large.")
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise APIError(400, "invalid_json", "A JSON object body is required.")
    return data


def string_param(data: dict, key: str, *, required: bool = True, default: str = "",
                 max_len: int | None = None) -> str:
    value = data.get(key, default)
    if not isinstance(value, str):
        raise APIError(400, "invalid_parameter", f"'{key}' must be a string.")
    value = value.strip()
    if required and not value:
        raise APIError(400, "missing_parameter", f"'{key}' is required.")
    if max_len is not None and len(value) > max_len:
        raise APIError(400, "invalid_parameter", f"'{key}' is too long.")
    return value


def int_param(data: dict, key: str, *, default: int | None = None,
              low: int | None = None, high: int | None = None, required: bool = False) -> int:
    if key not in data and not required:
        return default
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise APIError(400, "invalid_parameter", f"'{key}' must be an integer.")
    if low is not None and value < low:
        raise APIError(400, "invalid_parameter", f"'{key}' must be >= {low}.")
    if high is not None and value > high:
        raise APIError(400, "invalid_parameter", f"'{key}' must be <= {high}.")
    return value


def bool_param(data: dict, key: str, *, default: bool = False) -> bool:
    value = data.get(key, default)
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.lower() in {"true", "1", "yes", "on"}:
        return True
    if isinstance(value, str) and value.lower() in {"false", "0", "no", "off"}:
        return False
    raise APIError(400, "invalid_parameter", f"'{key}' must be a boolean.")


def choice_param(data: dict, key: str, choices, *, default=None, required=False):
    if key not in data and not required:
        return default
    value = data.get(key)
    if not isinstance(value, str) or value.lower() not in choices:
        raise APIError(400, "invalid_parameter", f"'{key}' must be one of: {', '.join(choices)}.")
    return value.lower()


def list_param(data: dict, key: str, *, low: int, high: int) -> list[str]:
    value = data.get(key)
    if not isinstance(value, list) or not low <= len(value) <= high:
        raise APIError(400, "invalid_parameter", f"'{key}' must be a list of {low}-{high} URLs.")
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise APIError(400, "invalid_parameter", f"'{key}' contains an invalid URL.")
    return [item.strip() for item in value]


def query_string(name: str, *, required: bool = True, default: str = "",
                 max_len: int = 2048) -> str:
    return string_param({name: request.args.get(name, default)}, name,
                        required=required, max_len=max_len)


def query_int(name: str, *, default: int, low: int | None = None,
              high: int | None = None) -> int:
    raw = request.args.get(name)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        raise APIError(400, "invalid_parameter", f"'{name}' must be an integer.") from None
    if low is not None and value < low:
        raise APIError(400, "invalid_parameter", f"'{name}' must be >= {low}.")
    if high is not None and value > high:
        raise APIError(400, "invalid_parameter", f"'{name}' must be <= {high}.")
    return value


def query_bool(name: str, *, default: bool = False) -> bool:
    raw = request.args.get(name)
    return default if raw is None else bool_param({name: raw}, name, default=default)


def domain_param(value: str) -> str:
    host = value.strip().lower().rstrip(".")
    if host.startswith(("http://", "https://")):
        host = urlsplit(host).hostname or ""
    try:
        ipaddress.ip_address(host)
        raise APIError(400, "invalid_domain", "An IP literal is not a domain name.")
    except ValueError:
        pass
    if not DOMAIN.match(host):
        raise APIError(400, "invalid_domain", "A valid domain name is required.")
    if host.endswith(BLOCKED_SUFFIXES):
        raise APIError(403, "blocked_url", "This domain is not allowed.")
    return host


BLOCKED_SUFFIXES = (".local", ".internal", ".localhost", ".test", ".invalid", ".home.arpa")


def parse_color(raw: str) -> dict:
    text = raw.strip().lower()
    if HEX.match(text):
        h = HEX.match(text).group(0).lstrip("#")
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    else:
        m = RGB.match(text)
        if m:
            r, g, b = (int(x) for x in m.groups())
            if not all(0 <= x <= 255 for x in (r, g, b)):
                raise APIError(400, "invalid_color", "RGB values must be 0-255.")
        else:
            m = HSL.match(text)
            if not m:
                raise APIError(400, "invalid_color", "Use HEX, RGB or HSL notation.")
            h, s, l = (float(x) for x in m.groups())
            if not 0 <= h <= 360 or not 0 <= s <= 100 or not 0 <= l <= 100:
                raise APIError(400, "invalid_color", "HSL values are out of range.")
            r, g, b = (round(c * 255) for c in colorsys.hls_to_rgb(h / 360, l / 100, s / 100))
    hh, ll, ss = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    hsl = {"h": round(hh * 360, 1), "s": round(ss * 100, 1), "l": round(ll * 100, 1)}

    def channel(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    luminance = round(0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b), 4)
    contrast_white = round(1.05 / (luminance + 0.05), 2)
    contrast_black = round((luminance + 0.05) / 0.05, 2)
    return {
        "hex": f"#{r:02X}{g:02X}{b:02X}",
        "rgb": {"r": r, "g": g, "b": b},
        "hsl": hsl,
        "luminance": luminance,
        "contrast": {"white": contrast_white, "black": contrast_black},
        "readable_text": "white" if contrast_white > contrast_black else "black",
    }


def parse_youtube_ref(value: str, kind: str) -> dict:
    parts = urlsplit(value if "://" in value else "https://" + value.lstrip("/"))
    host = (parts.hostname or "").lower()
    segments = [s for s in parts.path.split("/") if s]
    query = parse_qs(parts.query)
    youtube_host = host.endswith("youtube.com") or host.endswith("youtu.be")

    if kind == "video":
        candidate = ""
        if host.endswith("youtu.be") and segments:
            candidate = segments[0]
        elif youtube_host:
            if query.get("v"):
                candidate = query["v"][0]
            for marker in ("shorts", "embed", "live", "v"):
                if marker in segments:
                    i = segments.index(marker)
                    if i + 1 < len(segments):
                        candidate = segments[i + 1]
                        break
        elif VIDEO_ID.match(value):
            candidate = value
        if not VIDEO_ID.match(candidate):
            raise APIError(400, "invalid_video_id", "A YouTube video URL or 11-character ID is required.")
        return {"kind": "id", "value": candidate}

    if kind == "playlist":
        candidate = query.get("list", [""])[0] if youtube_host else ""
        if not candidate and not ("://" in value or "/" in value):
            candidate = value
        if not 10 <= len(candidate) <= 64 or not re.match(r"^[A-Za-z0-9_-]+$", candidate):
            raise APIError(400, "invalid_playlist_id", "A YouTube playlist URL or ID is required.")
        return {"kind": "id", "value": candidate}

    if CHANNEL_ID.match(value) or (youtube_host and segments and segments[0] == "channel"):
        candidate = (segments[1] if youtube_host and len(segments) > 1 else value)
        if not CHANNEL_ID.match(candidate):
            raise APIError(400, "invalid_channel_id", "Invalid YouTube channel ID.")
        return {"kind": "id", "value": candidate}
    handle = ""
    if value.startswith("@"):
        handle = value
    elif youtube_host:
        for marker in ("@", "c", "user"):
            if marker == "@":
                handle = next((s for s in segments if s.startswith("@")), "")
            elif marker in segments:
                i = segments.index(marker)
                if i + 1 < len(segments):
                    handle = segments[i + 1]
            if handle:
                break
    elif re.match(r"^[A-Za-z0-9_.\-]{1,50}$", value):
        handle = value
    if not handle:
        raise APIError(400, "invalid_channel", "A channel ID, @handle or channel URL is required.")
    kind_name = "handle" if handle.startswith("@") else "username"
    return {"kind": kind_name, "value": handle.lstrip("@") if kind_name == "handle" else handle}


def parse_snowflake(raw: str) -> dict:
    if not re.fullmatch(r"\d{1,19}", raw or ""):
        raise APIError(400, "invalid_snowflake", "A numeric Discord snowflake is required.")
    value = int(raw)
    if value >= 1 << 63:
        raise APIError(400, "invalid_snowflake", "Snowflake is out of range.")
    epoch_ms = 1420070400000 + (value >> 22)
    try:
        moment = dt.datetime.fromtimestamp(epoch_ms / 1000, dt.timezone.utc)
    except (OverflowError, OSError, ValueError):
        raise APIError(400, "invalid_snowflake", "Snowflake timestamp is out of range.") from None
    return {
        "id": raw,
        "timestamp": epoch_ms,
        "iso8601": moment.isoformat().replace("+00:00", "Z"),
        "unix": epoch_ms // 1000,
        "worker_id": (value >> 13) & 0x1FF,
        "process_id": (value >> 5) & 0x1F,
        "increment": value & 0x1F,
    }
