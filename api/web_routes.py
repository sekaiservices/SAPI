from __future__ import annotations

from flask import Blueprint, jsonify, request

from core.validation import json_body, query_string, string_param
from services import web

bp = Blueprint("web", __name__, url_prefix="/web")


@bp.get("/og")
def og():
    return jsonify(web.og(query_string("url")))


@bp.get("/domain")
def domain():
    return jsonify(web.domain(query_string("domain")))


@bp.get("/headers")
def headers():
    return jsonify(web.headers(query_string("url")))


@bp.post("/unshorten")
def unshorten():
    data = json_body()
    return jsonify(web.unshorten(string_param(data, "url", max_len=2048)))
