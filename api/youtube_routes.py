from __future__ import annotations

from flask import Blueprint, jsonify, request

from core.config import CONFIG
from core.validation import choice_param, query_int, query_string
from services import youtube

bp = Blueprint("youtube", __name__, url_prefix="/youtube")


@bp.get("/video")
def video():
    ref = query_string("video_url_or_id")
    return jsonify(youtube.video(ref))


@bp.get("/playlist")
def playlist():
    ref = query_string("playlist_url_or_id")
    limit = query_int("max_results", default=10, low=1, high=CONFIG.youtube_max_results)
    token = query_string("page_token", required=False, max_len=512)
    return jsonify(youtube.playlist(ref, limit, token))


@bp.get("/channel")
def channel():
    return jsonify(youtube.channel(query_string("channel_id_or_handle")))


@bp.get("/channel/videos")
def channel_videos():
    ref = query_string("channel_id_or_handle")
    limit = query_int("max_results", default=10, low=1, high=CONFIG.youtube_max_results)
    token = query_string("page_token", required=False, max_len=512)
    return jsonify(youtube.channel_videos(ref, limit, token))


@bp.get("/search")
def search():
    query = query_string("query", max_len=200)
    limit = query_int("max_results", default=10, low=1, high=CONFIG.youtube_max_results)
    raw_kind = request.args.get("type")
    kind = choice_param({"type": raw_kind}, "type", {"video", "playlist", "channel"}) if raw_kind else None
    return jsonify(youtube.search(query, limit, kind))
