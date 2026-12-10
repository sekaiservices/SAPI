from __future__ import annotations

from flask import Blueprint, jsonify

from core.config import CONFIG
from core.errors import APIError
from core.validation import (
    bool_param, choice_param, int_param, json_body, parse_snowflake,
    query_string, string_param,
)
from services import text

bp = Blueprint("text", __name__)


@bp.post("/text/clean")
def clean():
    data = json_body()
    raw = string_param(data, "text", max_len=CONFIG.max_text_chars)
    limit = int_param(data, "max_len", default=None, low=1, high=CONFIG.max_text_chars)
    return jsonify(text.clean(raw, limit, bool_param(data, "strip_markdown"),
                              bool_param(data, "collapse_spaces", default=True)))


@bp.post("/text/stats")
def stats():
    data = json_body()
    return jsonify(text.stats(string_param(data, "text", max_len=CONFIG.max_text_chars)))


@bp.post("/json/format")
def format_json():
    data = json_body()
    if "data" not in data:
        raise APIError(400, "missing_parameter", "'data' is required.")
    value = data["data"]
    if not isinstance(value, (str, dict, list, int, float, bool, type(None))):
        raise APIError(400, "invalid_json", "'data' must be JSON or a JSON string.")
    indent = int_param(data, "indent", default=2, low=0, high=8)
    return jsonify(text.format_json(value, indent, bool_param(data, "sort_keys")))


@bp.post("/text/case")
def change_case():
    data = json_body()
    raw = string_param(data, "text", max_len=CONFIG.max_text_chars)
    style = choice_param(data, "style", {"upper", "lower", "title", "snake", "kebab", "camel", "pascal"},
                         default="lower")
    return jsonify(text.change_case(raw, style))


@bp.post("/crypto/hash")
def crypto_hash():
    data = json_body()
    raw = string_param(data, "text", max_len=CONFIG.max_text_chars)
    algo = choice_param(data, "algo", {"sha256", "sha512", "md5", "blake2b"}, default="sha256")
    return jsonify(text.digest(raw, algo))


@bp.post("/encode/base64")
def base64_route():
    data = json_body()
    raw = string_param(data, "text", max_len=CONFIG.max_text_chars)
    action = choice_param(data, "action", {"encode", "decode"}, default="encode")
    return jsonify(text.base64_transform(raw, action, bool_param(data, "url_safe")))


@bp.get("/time/snowflake")
def snowflake():
    return jsonify(parse_snowflake(query_string("id", max_len=19)))
