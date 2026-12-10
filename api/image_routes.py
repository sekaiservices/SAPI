from __future__ import annotations

import urllib.parse

from flask import Blueprint, Response, jsonify

from core.config import CONFIG
from core.errors import APIError
from core.http import parse_url
from core.validation import choice_param, int_param, json_body, string_param
from services import image as images

bp = Blueprint("image", __name__)


@bp.post("/caption")
def caption():
    data = json_body()
    url = string_param(data, "image_url", max_len=2048)
    text = string_param(data, "caption", max_len=1500)
    fmt = choice_param(data, "format", {"png", "jpeg"}, default="png")
    body, mime = images.caption(url, text, fmt)
    return Response(body, content_type=mime)


@bp.post("/quote")
def quote():
    data = json_body()
    url = string_param(data, "avatar_url", max_len=2048)
    text = string_param(data, "quote", max_len=2000)
    author = string_param(data, "author", required=False, max_len=120)
    theme = choice_param(data, "theme", {"dark", "light"}, default="dark")
    body, mime = images.quote(url, text, author, theme)
    return Response(body, content_type=mime)


@bp.post("/utility/color")
def color():
    data = json_body()
    raw = string_param(data, "color", max_len=64)
    fmt = choice_param(data, "format", {"json", "png"}, default="json")
    result, mime = images.swatch(raw, fmt)
    return jsonify(result) if fmt == "json" else Response(result, content_type=mime)


@bp.post("/utility/palette")
def palette():
    data = json_body()
    url = string_param(data, "image_url", max_len=2048)
    count = int_param(data, "count", default=5, low=CONFIG.palette_min, high=CONFIG.palette_max)
    colors = images.palette(url, count)
    return jsonify({"count": len(colors), "colors": colors})


@bp.post("/utility/qr")
@bp.post("/utility/qr/text")
def qr_text():
    data = json_body()
    text = string_param(data, "text", max_len=2000)
    return _qr_response(text, data)


@bp.post("/utility/qr/url")
def qr_url():
    data = json_body()
    url = string_param(data, "url", max_len=2048)
    parts, _, _ = parse_url(url)
    return _qr_response(urllib.parse.urlunsplit((parts.scheme.lower(), parts.netloc, parts.path, parts.query, parts.fragment)), data)


def _qr_response(text: str, data: dict) -> Response:
    size = int_param(data, "size", default=CONFIG.qr_default_size, low=128, high=CONFIG.qr_max_size)
    fg = string_param(data, "fg", required=False, default="#000000", max_len=32)
    bg = string_param(data, "bg", required=False, default="#FFFFFF", max_len=32)
    body, mime = images.qr_code(text, size, fg, bg)
    return Response(body, content_type=mime)


@bp.post("/utility/thumbnail")
def thumbnail():
    data = json_body()
    url = string_param(data, "image_url", max_len=2048)
    w = int_param(data, "width", default=400, low=16, high=CONFIG.thumb_max_dim)
    h = int_param(data, "height", default=400, low=16, high=CONFIG.thumb_max_dim)
    fit = choice_param(data, "fit", {"cover", "contain", "fill"}, default="cover")
    fmt = choice_param(data, "format", {"webp", "jpeg", "png"}, default="webp")
    body, mime = images.thumbnail(url, w, h, fit, fmt)
    return Response(body, content_type=mime)


@bp.post("/utility/collage")
def collage():
    data = json_body()
    urls = data.get("image_urls")
    if not isinstance(urls, list) or not CONFIG.collage_min <= len(urls) <= CONFIG.collage_max:
        raise APIError(400, "invalid_parameter",
                       f"'image_urls' must be a list of {CONFIG.collage_min}-{CONFIG.collage_max} URLs.")
    urls = [string_param({"url": u}, "url", max_len=2048) for u in urls]
    cols = int_param(data, "cols", default=2, low=1, high=len(urls))
    gap = int_param(data, "gap", default=8, low=0, high=64)
    fmt = choice_param(data, "format", {"png", "jpeg"}, default="png")
    body, mime = images.collage(urls, cols, gap, fmt)
    return Response(body, content_type=mime)


@bp.post("/utility/circle-avatar")
def circle_avatar():
    data = json_body()
    url = string_param(data, "image_url", max_len=2048)
    size = int_param(data, "size", default=256, low=32, high=512)
    border = int_param(data, "border_width", default=0, low=0, high=32)
    color = string_param(data, "border_color", required=False, default="#FFFFFF", max_len=32)
    body, mime = images.circle_avatar(url, size, border, color)
    return Response(body, content_type=mime)


@bp.post("/utility/image-info")
def image_info():
    data = json_body()
    url = string_param(data, "image_url", max_len=2048)
    return jsonify(images.image_info(url))
