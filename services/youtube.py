from __future__ import annotations

import json
import re

from core.cache import cache
from core.config import CONFIG
from core.errors import APIError
from core.http import fetch_json
from core.validation import parse_youtube_ref

ISO_DURATION = re.compile(
    r"P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?"
)
THUMBS = ("maxres", "standard", "high", "medium", "default")


def _require_key() -> None:
    if not CONFIG.youtube_key:
        raise APIError(503, "youtube_unavailable", "YouTube API key is not configured.")


def _get(path: str, params: dict) -> dict:
    _require_key()
    query = {"key": CONFIG.youtube_key, **params}
    key = f"yt:{path}:{json.dumps(query, sort_keys=True)}"
    hit = cache.get(key)
    if hit is not None:
        return hit
    result = fetch_json(f"{CONFIG.youtube_api_base}/{path}", query)
    cache.set(key, result, size=len(json.dumps(result)))
    return result


def _limit(value: int | None, default: int = 10) -> int:
    return default if value is None else max(1, min(CONFIG.youtube_max_results, value))


def _duration(raw: str) -> tuple[int, str]:
    m = ISO_DURATION.match(raw or "")
    if not m:
        return 0, raw or ""
    weeks, days, hours, minutes, seconds = (int(x or 0) for x in m.groups())
    total = weeks * 604800 + days * 86400 + hours * 3600 + minutes * 60 + seconds
    return total, raw


def _thumb(snippet: dict) -> str | None:
    thumbs = snippet.get("thumbnails", {})
    return next((thumbs[k]["url"] for k in THUMBS if k in thumbs), None)


def _video(item: dict) -> dict:
    stats = item.get("statistics", {})
    content = item.get("contentDetails", {})
    snippet = item.get("snippet", {})
    seconds, iso = _duration(content.get("duration", ""))
    return {
        "id": item.get("id"),
        "title": snippet.get("title"),
        "description": snippet.get("description", "")[:500],
        "channel": snippet.get("channelTitle"),
        "channel_id": snippet.get("channelId"),
        "published_at": snippet.get("publishedAt"),
        "duration_seconds": seconds,
        "duration_iso": iso,
        "view_count": stats.get("viewCount"),
        "like_count": stats.get("likeCount"),
        "comment_count": stats.get("commentCount"),
        "thumbnail": _thumb(snippet),
        "url": f"https://www.youtube.com/watch?v={item.get('id')}",
    }


def video(ref: str) -> dict:
    ident = parse_youtube_ref(ref, "video")["value"]
    items = _get("videos", {
        "part": "snippet,contentDetails,statistics", "id": ident,
    }).get("items", [])
    if not items:
        raise APIError(404, "video_not_found", "Video not found.")
    return _video(items[0])


def playlist(ref: str, max_results: int | None, page_token: str | None) -> dict:
    ident = parse_youtube_ref(ref, "playlist")["value"]
    info = _get("playlists", {"part": "snippet,status", "id": ident}).get("items", [])
    if not info:
        raise APIError(404, "playlist_not_found", "Playlist not found.")
    s = info[0].get("snippet", {})
    params = {
        "part": "snippet,contentDetails", "playlistId": ident,
        "maxResults": _limit(max_results),
    }
    if page_token:
        params["pageToken"] = page_token
    page = _get("playlistItems", params)
    items = [{
        "video_id": (i.get("contentDetails") or {}).get("videoId"),
        "title": (i.get("snippet") or {}).get("title"),
        "position": (i.get("snippet") or {}).get("position"),
        "thumbnail": _thumb(i.get("snippet", {})),
    } for i in page.get("items", [])]
    return {
        "id": ident,
        "title": s.get("title"),
        "description": s.get("description", "")[:500],
        "channel": s.get("channelTitle"),
        "item_count": info[0].get("status", {}).get("itemCount"),
        "thumbnail": _thumb(s),
        "items": items,
        "next_page_token": page.get("nextPageToken"),
    }


def _channel_id(ref: str) -> str:
    parsed = parse_youtube_ref(ref, "channel")
    if parsed["kind"] == "id":
        return parsed["value"]
    key = "forHandle" if parsed["kind"] == "handle" else "forUsername"
    items = _get("channels", {"part": "id", key: parsed["value"]}).get("items", [])
    if not items:
        raise APIError(404, "channel_not_found", "Channel not found.")
    return items[0]["id"]


def channel(ref: str) -> dict:
    ident = _channel_id(ref)
    items = _get("channels", {
        "part": "snippet,statistics,brandingSettings", "id": ident,
    }).get("items", [])
    if not items:
        raise APIError(404, "channel_not_found", "Channel not found.")
    item = items[0]
    stats = item.get("statistics", {})
    snippet = item.get("snippet", {})
    return {
        "id": ident,
        "title": snippet.get("title"),
        "handle": snippet.get("customUrl"),
        "description": snippet.get("description", "")[:500],
        "published_at": snippet.get("publishedAt"),
        "subscribers": stats.get("subscriberCount"),
        "view_count": stats.get("viewCount"),
        "video_count": stats.get("videoCount"),
        "thumbnail": _thumb(snippet),
        "banner": (item.get("brandingSettings") or {}).get("image", {}).get("bannerExternalUrl"),
        "url": f"https://www.youtube.com/channel/{ident}",
    }


def channel_videos(ref: str, max_results: int | None, page_token: str | None) -> dict:
    ident = _channel_id(ref)
    params = {
        "part": "snippet", "channelId": ident, "order": "date", "type": "video",
        "maxResults": _limit(max_results),
    }
    if page_token:
        params["pageToken"] = page_token
    page = _get("search", params)
    items = [{
        "video_id": (i.get("id") or {}).get("videoId"),
        "title": (i.get("snippet") or {}).get("title"),
        "description": (i.get("snippet") or {}).get("description", "")[:300],
        "published_at": (i.get("snippet") or {}).get("publishedAt"),
        "thumbnail": _thumb(i.get("snippet", {})),
    } for i in page.get("items", [])]
    return {
        "channel_id": ident,
        "items": items,
        "next_page_token": page.get("nextPageToken"),
    }


def search(query: str, max_results: int | None, kind: str | None) -> dict:
    params = {"part": "snippet", "q": query, "maxResults": _limit(max_results)}
    if kind:
        params["type"] = kind
    page = _get("search", params)
    items = []
    for i in page.get("items", []):
        ident = i.get("id", {})
        snippet = i.get("snippet", {})
        items.append({
            "type": ident.get("kind", "").replace("youtube#", ""),
            "id": ident.get("videoId") or ident.get("playlistId") or ident.get("channelId"),
            "title": snippet.get("title"),
            "channel": snippet.get("channelTitle"),
            "description": snippet.get("description", "")[:300],
            "published_at": snippet.get("publishedAt"),
            "thumbnail": _thumb(snippet),
        })
    return {"query": query, "items": items, "next_page_token": page.get("nextPageToken")}
