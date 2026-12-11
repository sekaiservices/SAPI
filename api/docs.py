from __future__ import annotations

import time
from html import escape

from flask import Blueprint, Response, jsonify

from core.cache import cache
from core.config import CONFIG

bp = Blueprint("docs", __name__)


@bp.get("/health")
def health():
    return jsonify({
        "status": "ok",
        "service": CONFIG.app_name,
        "uptime_seconds": round(time.monotonic() - current_app_started(), 2),
        "checks": {
            "api_key_enabled": bool(CONFIG.api_key),
            "youtube_configured": bool(CONFIG.youtube_key),
            "tunnel_enabled": CONFIG.cloudflared_enabled,
            "cache_entries": cache.size(),
        },
    })


def current_app_started() -> float:
    from flask import current_app
    return current_app.extensions["started_at"]


ENDPOINTS = [
    ("Docs & Health", [
        dict(method="GET", path="/docs", summary="This self-contained HTML reference.",
             params=[], request="GET /docs", response="text/html document", errors=[]),
        dict(method="GET", path="/health", summary="Uptime and config readiness flags. No secrets are returned.",
             params=[], request="GET /health",
             response='{"status": "ok", "uptime_seconds": 184.2, "checks": {"api_key_enabled": false, "youtube_configured": false, "tunnel_enabled": false, "cache_entries": 3}}',
             errors=[]),
    ]),
    ("Image & Media Utility", [
        dict(method="POST", path="/caption",
             summary="Adds a white banner with uppercase Anton text above an image; lines wrap to the image width.",
             params=[("image_url", "REQ", "Public http(s) image URL"),
                     ("caption", "REQ", "Text for the banner (max 1500 chars)"),
                     ("format", "OPT", "png or jpeg (default png)")],
             request='{"image_url": "https://example.com/a.png", "caption": "hello world", "format": "png"}',
             response="Raw PNG/JPEG bytes; Content-Type: image/png or image/jpeg",
             errors=["invalid_url", "blocked_url", "invalid_image", "payload_too_large"]),
        dict(method="POST", path="/quote",
             summary="Quote card: circular avatar fades into the background, wrapped quote and optional author on the right.",
             params=[("avatar_url", "REQ", "Public http(s) avatar URL"),
                     ("quote", "REQ", "Quote text (max 2000 chars)"),
                     ("author", "OPT", "Attribution line (max 120 chars)"),
                     ("theme", "OPT", "dark or light (default dark)")],
             request='{"avatar_url": "https://example.com/me.png", "quote": "Ship it.", "author": "Ada", "theme": "dark"}',
             response="Raw PNG bytes; Content-Type: image/png",
             errors=["invalid_url", "invalid_image", "payload_too_large"]),
        dict(method="POST", path="/utility/color",
             summary="Parse HEX/RGB/HSL into normalized values, contrast info or a swatch image.",
             params=[("color", "REQ", 'HEX (#fff/#ffffff), "rgb(1,2,3)" or "hsl(120,50%,50%)"'),
                     ("format", "OPT", "json or png (default json)")],
             request='{"color": "#4A90E2", "format": "json"}',
             response='{"hex": "#4A90E2", "rgb": {"r": 74, "g": 144, "b": 226}, "hsl": {"h": 212.1, "s": 72.4, "l": 58.8}, "luminance": 0.2784, "contrast": {"white": 3.15, "black": 6.57}, "readable_text": "black"}',
             errors=["invalid_color", "invalid_parameter"]),
        dict(method="POST", path="/utility/palette",
             summary="Dominant colors via Pillow quantization. Returns HEX/RGB for embed colors.",
             params=[("image_url", "REQ", "Public http(s) image URL"),
                     ("count", "OPT", f"3–{CONFIG.palette_max} colors (default 5)")],
             request='{"image_url": "https://example.com/a.jpg", "count": 5}',
             response='{"count": 2, "colors": [{"hex": "#1A2B3C", "rgb": {"r": 26, "g": 43, "b": 60}, "pixels": 8100}]}',
             errors=["invalid_url", "invalid_image", "payload_too_large"]),
        dict(method="POST", path="/utility/qr/text",
             summary="QR PNG for arbitrary text. `/utility/qr` is a compatibility alias.",
             params=[("text", "REQ", "Payload (max 2000 chars)"),
                     ("size", "OPT", f"128–{CONFIG.qr_max_size} px (default {CONFIG.qr_default_size})"),
                     ("fg", "OPT", "Foreground color (default #000000)"),
                     ("bg", "OPT", "Background color (default #FFFFFF)")],
             request='{"text": "hello world", "size": 512}',
             response="Raw PNG bytes; Content-Type: image/png",
             errors=["invalid_parameter", "invalid_color"]),
        dict(method="POST", path="/utility/qr/url",
             summary="QR PNG for a URL. The URL is validated with the same SSRF rules as the fetch helpers.",
             params=[("url", "REQ", "Public http(s) URL (max 2048 chars)"),
                     ("size", "OPT", f"128–{CONFIG.qr_max_size} px (default {CONFIG.qr_default_size})"),
                     ("fg", "OPT", "Foreground color (default #000000)"),
                     ("bg", "OPT", "Background color (default #FFFFFF)")],
             request='{"url": "https://example.com", "size": 512}',
             response="Raw PNG bytes; Content-Type: image/png",
             errors=["invalid_url", "blocked_url", "invalid_parameter", "invalid_color"]),
        dict(method="POST", path="/utility/thumbnail",
             summary="Resize/crop an image to compact dimensions for embeds, avatars and previews.",
             params=[("image_url", "REQ", "Public http(s) image URL"),
                     ("width", "OPT", f"16–{CONFIG.thumb_max_dim} px (default 400)"),
                     ("height", "OPT", f"16–{CONFIG.thumb_max_dim} px (default 400)"),
                     ("fit", "OPT", "cover, contain or fill (default cover)"),
                     ("format", "OPT", "webp, jpeg or png (default webp)")],
             request='{"image_url": "https://example.com/a.jpg", "width": 320, "height": 180, "fit": "cover", "format": "webp"}',
             response="Raw WebP/JPEG/PNG bytes with the matching Content-Type",
             errors=["invalid_url", "invalid_image", "payload_too_large"]),
        dict(method="POST", path="/utility/collage",
             summary=f"Join {CONFIG.collage_min}–{CONFIG.collage_max} images into a compact grid.",
             params=[("image_urls", "REQ", f"List of {CONFIG.collage_min}–{CONFIG.collage_max} public image URLs"),
                     ("cols", "OPT", "Columns, 1 to number of images (default 2)"),
                     ("gap", "OPT", "Gap in px, 0–64 (default 8)"),
                     ("format", "OPT", "png or jpeg (default png)")],
             request='{"image_urls": ["https://example.com/a.jpg", "https://example.com/b.jpg"], "cols": 2}',
             response="Raw PNG/JPEG bytes with the matching Content-Type",
             errors=["invalid_parameter", "invalid_url", "invalid_image", "payload_too_large"]),
        dict(method="POST", path="/utility/circle-avatar",
             summary="Center-cropped transparent circular avatar with an optional colored ring.",
             params=[("image_url", "REQ", "Public http(s) image URL"),
                     ("size", "OPT", "32–512 px (default 256)"),
                     ("border_width", "OPT", "0–32 px (default 0)"),
                     ("border_color", "OPT", "Ring color (default #FFFFFF)")],
             request='{"image_url": "https://example.com/me.jpg", "size": 256, "border_width": 4}',
             response="Raw transparent PNG bytes; Content-Type: image/png",
             errors=["invalid_url", "invalid_image", "invalid_color"]),
        dict(method="POST", path="/utility/image-info",
             summary="Inspect dimensions, aspect, format, mode, frame count and byte size without decoding pixels.",
             params=[("image_url", "REQ", "Public http(s) image URL")],
             request='{"image_url": "https://example.com/a.gif"}',
             response='{"width": 480, "height": 320, "aspect_ratio": 1.5, "format": "GIF", "mode": "P", "animated": true, "frames": 12, "bytes": 24576}',
             errors=["invalid_url", "invalid_image", "payload_too_large"]),
    ]),
    ("YouTube", [
        dict(method="GET", path="/youtube/video",
             summary="Video metadata, duration, counts and best thumbnail.",
             params=[("video_url_or_id", "REQ", "Watch/shorts/embed URL, youtu.be link or 11-char ID")],
             request="GET /youtube/video?video_url_or_id=dQw4w9WgXcQ",
             response='{"id": "dQw4w9WgXcQ", "title": "...", "channel": "...", "duration_seconds": 212, "view_count": "..."}',
             errors=["youtube_unavailable", "invalid_video_id", "video_not_found", "upstream_error"]),
        dict(method="GET", path="/youtube/playlist",
             summary="Playlist metadata and a page of items.",
             params=[("playlist_url_or_id", "REQ", "Playlist URL or ID"),
                     ("max_results", "OPT", f"1–{CONFIG.youtube_max_results} (default 10)"),
                     ("page_token", "OPT", "Pagination token from a previous response")],
             request="GET /youtube/playlist?playlist_url_or_id=PL123&max_results=10",
             response='{"id": "PL123", "title": "...", "items": [{"video_id": "...", "title": "..."}]}',
             errors=["youtube_unavailable", "invalid_playlist_id", "playlist_not_found"]),
        dict(method="GET", path="/youtube/channel",
             summary="Channel metadata by channel ID, @handle, /c/, /user/ or channel URL.",
             params=[("channel_id_or_handle", "REQ", "UC… ID, @handle or channel URL")],
             request="GET /youtube/channel?channel_id_or_handle=@youtube",
             response='{"id": "UC...", "title": "YouTube", "subscribers": "...", "video_count": "..."}',
             errors=["youtube_unavailable", "invalid_channel", "channel_not_found"]),
        dict(method="GET", path="/youtube/channel/videos",
             summary="Recent uploads from a channel, newest first.",
             params=[("channel_id_or_handle", "REQ", "UC… ID, @handle or channel URL"),
                     ("max_results", "OPT", f"1–{CONFIG.youtube_max_results} (default 10)"),
                     ("page_token", "OPT", "Pagination token")],
             request="GET /youtube/channel/videos?channel_id_or_handle=UCxyz&max_results=5",
             response='{"channel_id": "UCxyz", "items": [{"video_id": "...", "title": "..."}]}',
             errors=["youtube_unavailable", "invalid_channel", "channel_not_found"]),
        dict(method="GET", path="/youtube/search",
             summary="Search videos, playlists or channels with a hard result cap.",
             params=[("query", "REQ", "Search terms (max 200 chars)"),
                     ("max_results", "OPT", f"1–{CONFIG.youtube_max_results} (default 10)"),
                     ("type", "OPT", "video, playlist or channel (default: all)")],
             request="GET /youtube/search?query=lofi&type=video&max_results=5",
             response='{"query": "lofi", "items": [{"type": "video", "id": "...", "title": "..."}]}',
             errors=["youtube_unavailable", "invalid_parameter", "upstream_error"]),
    ]),
    ("Web & Network Helpers", [
        dict(method="GET", path="/web/og",
             summary="Open Graph and meta tags for a public URL (cached briefly).",
             params=[("url", "REQ", "Public http(s) URL")],
             request="GET /web/og?url=https://example.com",
             response='{"url": "https://example.com", "status": 200, "title": "...", "description": "...", "image": "...", "site_name": "...", "theme_color": "..."}',
             errors=["invalid_url", "blocked_url", "dns_error", "upstream_error"]),
        dict(method="GET", path="/web/domain",
             summary="Short-timeout DNS summary: A, AAAA, MX and TXT records.",
             params=[("domain", "REQ", "Domain name, with or without scheme")],
             request="GET /web/domain?domain=example.com",
             response='{"domain": "example.com", "reachable": true, "a": ["93.184.216.34"], "aaaa": [], "mx": [], "txt": []}',
             errors=["invalid_domain", "blocked_url"]),
        dict(method="GET", path="/web/headers",
             summary="Response status, final URL, redirect count and safe headers; SSRF-checked on every hop.",
             params=[("url", "REQ", "Public http(s) URL")],
             request="GET /web/headers?url=https://example.com",
             response='{"url": "...", "final_url": "...", "status": 200, "redirects": 0, "content_type": "text/html", "headers": {...}}',
             errors=["invalid_url", "blocked_url", "too_many_redirects", "upstream_error"]),
        dict(method="POST", path="/web/unshorten",
             summary="Resolve a shortened URL; every redirect hop is re-validated against SSRF rules.",
             params=[("url", "REQ", "Public http(s) URL")],
             request='{"url": "https://t.co/abc"}',
             response='{"original_url": "...", "final_url": "...", "status": 200, "redirects": 1, "chain": ["...", "..."]}',
             errors=["invalid_url", "blocked_url", "too_many_redirects", "upstream_error"]),
    ]),
    ("Text, Data & Bot Helpers", [
        dict(method="POST", path="/text/clean",
             summary="Strip zero-width/control characters, optional markdown, collapse spaces and truncate on word boundaries.",
             params=[("text", "REQ", "Input text"),
                     ("max_len", "OPT", f"1–{CONFIG.max_text_chars} (default unlimited)"),
                     ("strip_markdown", "OPT", "boolean (default false)"),
                     ("collapse_spaces", "OPT", "boolean (default true)")],
             request='{"text": "**hello**   world", "strip_markdown": true}',
             response='{"text": "hello world", "chars": 11, "truncated": false}',
             errors=["missing_parameter", "invalid_parameter"]),
        dict(method="POST", path="/text/stats",
             summary="Character, byte, word and line counts plus estimated reading time (200 wpm).",
             params=[("text", "REQ", "Input text")],
             request='{"text": "hello world"}',
             response='{"chars": 11, "bytes": 11, "words": 2, "lines": 1, "reading_minutes": 1}',
             errors=["missing_parameter", "invalid_parameter"]),
        dict(method="POST", path="/json/format",
             summary="Validate and pretty-print or minify JSON; payloads are size-capped.",
             params=[("data", "REQ", "Any JSON value, or a string containing JSON"),
                     ("indent", "OPT", "0–8 spaces; 0 minifies (default 2)"),
                     ("sort_keys", "OPT", "boolean (default false)")],
             request='{"data": "{\\"b\\":2,\\"a\\":1}", "sort_keys": true}',
             response='{"json": "{\\n  \\"a\\": 1,\\n  \\"b\\": 2\\n}", "chars": 22}',
             errors=["missing_parameter", "invalid_json", "payload_too_large"]),
        dict(method="POST", path="/crypto/hash",
             summary="Standard hashlib digests. MD5 is for checksums, not security.",
             params=[("text", "REQ", "Input text"),
                     ("algo", "OPT", "sha256, sha512, md5 or blake2b (default sha256)")],
             request='{"text": "hello", "algo": "sha256"}',
             response='{"algo": "sha256", "hex": "2cf24dba5fb0a30e26e83b2ac5b9e29e..."}',
             errors=["invalid_parameter", "missing_parameter"]),
        dict(method="POST", path="/encode/base64",
             summary="Base64 encode/decode, optionally URL-safe; strict decode validation.",
             params=[("text", "REQ", "Input or Base64 string"),
                     ("action", "OPT", "encode or decode (default encode)"),
                     ("url_safe", "OPT", "boolean (default false)")],
             request='{"text": "hello", "action": "encode"}',
             response='{"action": "encode", "result": "aGVsbG8="}',
             errors=["invalid_base64", "invalid_parameter"]),
        dict(method="GET", path="/time/snowflake",
             summary="Decode a Discord snowflake into UTC/ISO time, epoch and ID fields.",
             params=[("id", "REQ", "Numeric Discord snowflake")],
             request="GET /time/snowflake?id=175792613283225601",
             response='{"id": "175792613283225601", "timestamp": 1427697493829, "iso8601": "2015-03-30T07:18:13.829Z", "unix": 1427697493, "worker_id": 0, "process_id": 0, "increment": 1}',
             errors=["invalid_snowflake", "missing_parameter"]),
        dict(method="POST", path="/text/case",
             summary="Convert text between upper, lower, title, snake, kebab, camel and pascal case.",
             params=[("text", "REQ", "Input text"),
                     ("style", "OPT", "upper, lower, title, snake, kebab, camel or pascal (default lower)")],
             request='{"text": "hello brave world", "style": "snake"}',
             response='{"style": "snake", "text": "hello_brave_world"}',
             errors=["invalid_parameter", "missing_parameter"]),
    ]),
    ("General Utilities", [
        dict(method="POST", path="/utility/uuid",
             summary="Generate 1–100 random UUID v4 values.",
             params=[("count", "OPT", "1–100 (default 1)")],
             request='{"count": 2}',
             response='{"count": 2, "uuids": ["...", "..."]}',
             errors=["invalid_parameter"]),
        dict(method="POST", path="/utility/url",
             summary="Parse a public URL into scheme, host, port, path, query params and extension (SSRF-checked).",
             params=[("url", "REQ", "Public http(s) URL")],
             request='{"url": "https://example.com/a/b.jpg?x=1&x=2"}',
             response='{"scheme": "https", "host": "example.com", "port": 443, "path": "/a/b.jpg", "query": {"x": ["1", "2"]}, "extension": "jpg"}',
             errors=["invalid_url", "blocked_url"]),
        dict(method="POST", path="/utility/ip",
             summary="Validate and classify an IPv4/IPv6 address; returns reverse DNS pointer and integer form.",
             params=[("ip", "REQ", "IPv4 or IPv6 address")],
             request='{"ip": "127.0.0.1"}',
             response='{"ip": "127.0.0.1", "version": 4, "public": false, "type": "loopback", "reverse_pointer": "1.0.0.127.in-addr.arpa.", "integer": 2130706433}',
             errors=["invalid_ip"]),
        dict(method="POST", path="/utility/http-status",
             summary="Look up an HTTP status code by number, or search phrases by name.",
             params=[("status", "REQ", "Code (404) or phrase fragment (not found)")],
             request='{"status": "404"}',
             response='{"code": 404, "phrase": "Not Found", "description": "...", "category": "4xx"}',
             errors=["status_not_found"]),
        dict(method="POST", path="/utility/timestamp",
             summary="Convert Unix seconds/ms or ISO-8601 into UTC, Unix and a named IANA timezone.",
             params=[("value", "REQ", "Unix seconds, milliseconds or ISO-8601 string"),
                     ("tz", "OPT", "IANA timezone, e.g. Asia/Tokyo (default UTC)")],
             request='{"value": "1700000000", "tz": "Asia/Tokyo"}',
             response='{"unix": 1700000000, "unix_ms": 1700000000000, "utc": "2023-11-14T22:13:20Z", "local": "2023-11-15T07:13:20+09:00", "timezone": "Asia/Tokyo"}',
             errors=["invalid_timestamp", "invalid_timezone"]),
        dict(method="GET", path="/time/now",
             summary="Current time in UTC and an optional IANA timezone.",
             params=[("tz", "OPT", "IANA timezone, e.g. Europe/London (default UTC)")],
             request="GET /time/now?tz=Europe/London",
             response='{"unix": 1765358400, "utc": "2025-12-10T12:00:00Z", "local": "2025-12-10T12:00:00+00:00", "timezone": "Europe/London"}',
             errors=["invalid_timezone"]),
        dict(method="POST", path="/utility/password",
             summary="Estimate password strength: length, character classes and entropy. Nothing is stored.",
             params=[("password", "REQ", "Password to assess (max 1024 chars)")],
             request='{"password": "correct horse battery staple"}',
             response='{"chars": 28, "classes": 2, "entropy_bits": 131.4, "score": "very strong", "has_lower": true, "has_upper": false, "has_digit": false, "has_symbol": false}',
             errors=["missing_parameter"]),
    ]),
    ("Roleplay GIFs", [
        dict(method="GET", path="/roleplay/categories",
             summary="List all available roleplay GIF categories with their GIF counts.",
             params=[],
             request="GET /roleplay/categories",
             response='{"hug": 40, "kiss": 36, "pat": 27, "slap": 25, "cuddle": 29, ...}',
             errors=["index_unavailable"]),
        dict(method="GET", path="/roleplay/random",
             summary="Get a completely random GIF from a random category.",
             params=[],
             request="GET /roleplay/random",
             response='{"category": "cuddle", "url": "https://cdn.sekaibot.top/roleplay-gifs/cuddle/12.gif"}',
             errors=["index_unavailable"]),
        dict(method="GET", path="/roleplay/<category>",
             summary="Get a random GIF from the specified category.",
             params=[("category", "REQ", "Category name (e.g. hug, kiss, pat, slap, cuddle)")],
             request="GET /roleplay/hug",
             response='{"category": "hug", "url": "https://cdn.sekaibot.top/roleplay-gifs/hug/7.gif"}',
             errors=["category_not_found", "index_unavailable"]),
        dict(method="GET", path="/roleplay/<category>/info",
             summary="Get information about a specific category including GIF count and CDN base URL.",
             params=[("category", "REQ", "Category name")],
             request="GET /roleplay/hug/info",
             response='{"category": "hug", "count": 40, "cdn_url": "https://cdn.sekaibot.top/roleplay-gifs/hug/"}',
             errors=["category_not_found", "index_unavailable"]),
        dict(method="GET", path="/roleplay/<category>/<number>",
             summary="Get a specific GIF by category and number.",
             params=[("category", "REQ", "Category name"),
                     ("number", "REQ", "GIF number (1-based, up to category count)")],
             request="GET /roleplay/hug/7",
             response='{"category": "hug", "number": 7, "url": "https://cdn.sekaibot.top/roleplay-gifs/hug/7.gif"}',
             errors=["category_not_found", "gif_not_found", "index_unavailable"]),
    ]),
]

ERROR_CODES = {
    "invalid_request": "400 – malformed request",
    "missing_parameter": "400 – a required parameter is absent",
    "invalid_parameter": "400 – a parameter has the wrong type or value",
    "invalid_json": "400 – body or data is not valid JSON",
    "invalid_url": "400 – scheme is not http/https or the URL is malformed",
    "blocked_url": "403 – host/address is private, reserved or loopback",
    "dns_error": "400 – hostname could not be resolved",
    "invalid_domain": "400 – domain name is malformed",
    "invalid_color": "400 – color notation is not supported",
    "invalid_image": "400 – URL did not return a usable image",
    "invalid_video_id": "400 – video URL or ID is invalid",
    "invalid_playlist_id": "400 – playlist URL or ID is invalid",
    "invalid_channel": "400 – channel reference is invalid",
    "invalid_channel_id": "400 – channel ID is invalid",
    "invalid_snowflake": "400 – snowflake is not a valid numeric ID",
    "invalid_base64": "400 – input is not valid Base64",
    "invalid_ip": "400 – IP address is malformed",
    "invalid_timestamp": "400 – timestamp is malformed or out of range",
    "invalid_timezone": "400 – unknown IANA timezone",
    "status_not_found": "404 – no matching HTTP status",
    "payload_too_large": "413 – input or upstream response exceeds the byte cap",
    "unauthorized": "401 – missing or wrong API key",
    "forbidden": "403 – request refused",
    "not_found": "404 – endpoint or resource not found",
    "method_not_allowed": "405 – wrong HTTP method",
    "too_many_redirects": "400 – redirect chain exceeded the cap",
    "upstream_error": "502 – upstream fetch failed or returned invalid data",
    "youtube_unavailable": "503 – YT_KEY is not configured",
    "video_not_found": "404 – video not found",
    "playlist_not_found": "404 – playlist not found",
    "channel_not_found": "404 – channel not found",
    "category_not_found": "404 – roleplay category does not exist",
    "gif_not_found": "404 – GIF number not found in category",
    "index_unavailable": "503 – roleplay GIF index is temporarily unavailable",
    "internal_error": "500 – unexpected server error",
}

HEAD = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SAPI — Sekai API</title><style>
:root{color-scheme:light dark}*{box-sizing:border-box}
body{font:15px/1.55 system-ui,-apple-system,Segoe UI,sans-serif;margin:0 auto;max-width:1000px;padding:2rem 1.2rem 5rem;color:#222;background:#fff}
@media (prefers-color-scheme:dark){body{color:#e6e6e6;background:#151515}}
h1{margin-bottom:.2rem}h1 span{font-weight:400;color:#888;font-size:.6em}
h2{margin-top:3rem;border-bottom:2px solid #4a90e2;padding-bottom:.4rem;font-size:1.3rem}
article{padding:1rem 0;border-bottom:1px solid #ddd}
h3{margin:0 0 .4rem}.m{display:inline-block;min-width:3.6rem;font:700 .72rem/1.6 ui-monospace,monospace;text-align:center;border-radius:4px;background:#4a90e2;color:#fff}
.m.GET{background:#2e9e5b}.m.POST{background:#4a90e2}
code,pre{font:13px/1.45 ui-monospace,SFMono-Regular,Consolas,monospace}
pre{white-space:pre-wrap;word-break:break-word;background:#f4f4f6;padding:.7rem;border-radius:6px;margin:.35rem 0}
@media (prefers-color-scheme:dark){pre{background:#232323}article{border-color:#333}}
table{border-collapse:collapse;width:100%;margin:.5rem 0}td,th{text-align:left;padding:.25rem .5rem;border-bottom:1px solid #eee;vertical-align:top}
th{color:#888;font-weight:600;width:11rem}.req{color:#c0392b;font-weight:700}.opt{color:#888}
small{color:#888}a{color:#4a90e2}
</style></head><body>
<h1>SAPI <span>Sekai API — lightweight Flask data API</span></h1>
<p>All POST endpoints take a JSON object body. All GET endpoints take query-string parameters.
<strong>REQ</strong> = required, <strong>OPT</strong> = optional. Image endpoints return raw bytes with the right
<code>Content-Type</code>; every other endpoint returns JSON. Errors always look like
<code>{"error":{"code":"...","message":"..."}}</code>.</p>
<p><small>Auth is optional: set <code>SAPI_API_KEY</code> in the environment, then send
<code>X-API-Key: …</code> or <code>Authorization: Bearer …</code>. <code>/health</code> and <code>/docs</code> stay public.</small></p>
"""


def docs_html() -> str:
    parts = [HEAD]
    for category, rows in ENDPOINTS:
        parts.append(f"<h2>{escape(category)}</h2>")
        for row in rows:
            parts.append("<article>")
            method = row["method"]
            parts.append(
                f'<h3><span class="m {method}">{method}</span> <code>{escape(row["path"])}</code></h3>'
            )
            parts.append(f'<p>{escape(row["summary"])}</p>')
            if row["params"]:
                parts.append("<table><tbody>")
                for name, kind, description in row["params"]:
                    klass = "req" if kind == "REQ" else "opt"
                    parts.append(
                        f'<tr><th><code>{escape(name)}</code> <span class="{klass}">{kind}</span></th>'
                        f'<td>{escape(description)}</td></tr>'
                    )
                parts.append("</tbody></table>")
            parts.append(f"<small>Request</small><pre>{escape(row['request'])}</pre>")
            parts.append(f"<small>Response</small><pre>{escape(row['response'])}</pre>")
            if row["errors"]:
                parts.append("<small>Errors: " + ", ".join(escape(e) for e in row["errors"]) + "</small>")
            parts.append("</article>")
    parts.append("<h2>Error codes</h2><table><tbody>")
    for code, meaning in ERROR_CODES.items():
        parts.append(f"<tr><th><code>{escape(code)}</code></th><td>{escape(meaning)}</td></tr>")
    parts.append("</tbody></table>")
    parts.append("<p><small>Generated by SAPI. Outbound URLs are restricted to public http(s) hosts, "
                 "responses are byte-capped and redirects are re-checked at every hop.</small></p></body></html>")
    return "".join(parts)


@bp.get("/docs")
def docs():
    return Response(docs_html(), content_type="text/html; charset=utf-8")
