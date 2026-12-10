from __future__ import annotations

from flask import Blueprint, jsonify, request

from core.errors import APIError
from core.validation import choice_param, int_param, json_body, query_string, string_param
from services import utility

bp = Blueprint("utility", __name__)


@bp.post("/utility/uuid")
def uuid_route():
    data = json_body()
    count = int_param(data, "count", default=1, low=1, high=100)
    return jsonify(utility.uuid_batch(count))


@bp.post("/utility/url")
def url_route():
    data = json_body()
    return jsonify(utility.url_info(string_param(data, "url", max_len=2048)))


@bp.post("/utility/ip")
def ip_route():
    data = json_body()
    return jsonify(utility.ip_info(string_param(data, "ip", max_len=64)))


@bp.post("/utility/http-status")
def http_status_route():
    data = json_body()
    return jsonify(utility.http_status(string_param(data, "status", max_len=32)))


@bp.post("/utility/timestamp")
def timestamp_route():
    data = json_body()
    value = string_param(data, "value", max_len=64)
    tz = string_param(data, "tz", required=False, max_len=64)
    return jsonify(utility.timestamp(value, tz))


@bp.get("/time/now")
def now_route():
    tz = request.args.get("tz", "")
    if len(tz) > 64:
        raise APIError(400, "invalid_parameter", "'tz' is too long.")
    return jsonify(utility.now(tz or None))


@bp.post("/utility/password")
def password_route():
    data = json_body()
    value = string_param(data, "password", max_len=1024)
    return jsonify(utility.password_strength(value))
