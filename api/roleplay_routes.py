from __future__ import annotations

from flask import Blueprint, jsonify

from core.errors import APIError
from core.validation import int_param, query_int, query_string
from services import roleplay

bp = Blueprint("roleplay", __name__, url_prefix="/roleplay")


@bp.get("/categories")
def list_categories():
    return jsonify(roleplay.list_categories())


@bp.get("/random")
def random_gif():
    return jsonify(roleplay.get_random_gif())


@bp.get("/<category>/info")
def category_info(category: str):
    return jsonify(roleplay.get_category_info(category))


@bp.get("/<category>")
def random_category_gif(category: str):
    return jsonify(roleplay.get_random_gif(category))


@bp.get("/<category>/<number>")
def specific_gif(category: str, number: int):
    return jsonify(roleplay.get_specific_gif(category, number))
