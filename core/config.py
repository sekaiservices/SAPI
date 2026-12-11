from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"


def load_env_file(path=ENV_FILE) -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return values
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        values[key.strip()] = value
    return values


def _environment(env=None):
    if env is not None:
        return env
    merged = load_env_file()
    merged.update(os.environ)
    return merged


def _str(env, key, default):
    value = env.get(key)
    return default if value is None or value == "" else value


def _opt(env, key):
    value = env.get(key)
    return None if value is None or value == "" else value


def _bool(env, key, default):
    value = env.get(key)
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _int(env, key, default, low=None, high=None):
    try:
        value = int(_str(env, key, str(default)))
    except (TypeError, ValueError):
        value = default
    if low is not None:
        value = max(low, value)
    if high is not None:
        value = min(high, value)
    return value


def _float(env, key, default, low=None, high=None):
    try:
        value = float(_str(env, key, str(default)))
    except (TypeError, ValueError):
        value = default
    if low is not None:
        value = max(low, value)
    if high is not None:
        value = min(high, value)
    return value


def _default_tunnel_config() -> str | None:
    for path in (Path.home() / ".cloudflared" / "config.yml", Path("/etc/cloudflared/config.yml")):
        if path.is_file():
            return str(path)
    return None


@dataclass(frozen=True)
class Config:
    app_name: str
    env: str
    debug: bool
    root: Path

    host: str
    port: int
    workers: int
    max_requests: int
    max_requests_jitter: int
    timeout: int
    graceful_timeout: int
    keep_alive: int

    api_key: str | None
    trusted_proxies: int

    request_timeout: float
    connect_timeout: float
    max_redirects: int
    max_download_bytes: int
    max_json_bytes: int
    max_text_chars: int

    cache_ttl: int
    cache_max_entries: int
    cache_max_value_bytes: int

    max_image_pixels: int
    max_image_bytes: int
    collage_min: int
    collage_max: int
    qr_default_size: int
    qr_max_size: int
    thumb_max_dim: int
    palette_min: int
    palette_max: int
    anton_font_path: Path

    youtube_key: str | None
    youtube_api_base: str
    youtube_max_results: int

    cloudflared_enabled: bool
    cloudflared_token: str | None
    cloudflared_config: str | None

    roleplay_cdn_index_url: str
    roleplay_cdn_base_url: str
    roleplay_refresh_interval: int

    @classmethod
    def from_env(cls, env=None) -> "Config":
        e = _environment(env)
        root = ROOT
        return cls(
            app_name=_str(e, "SAPI_APP_NAME", "SAPI (Sekai API)"),
            env=_str(e, "SAPI_ENV", "production"),
            debug=_bool(e, "SAPI_DEBUG", False),
            root=root,
            host=_str(e, "SAPI_HOST", "127.0.0.1"),
            port=_int(e, "SAPI_PORT", 8000, 1, 65535),
            workers=_int(e, "SAPI_WORKERS", 1, 1, 2),
            max_requests=_int(e, "SAPI_MAX_REQUESTS", 1000, 1),
            max_requests_jitter=_int(e, "SAPI_MAX_REQUESTS_JITTER", 100, 0),
            timeout=_int(e, "SAPI_TIMEOUT", 30, 1),
            graceful_timeout=_int(e, "SAPI_GRACEFUL_TIMEOUT", 30, 1),
            keep_alive=_int(e, "SAPI_KEEP_ALIVE", 2, 0),
            api_key=_opt(e, "SAPI_API_KEY"),
            trusted_proxies=_int(e, "SAPI_TRUSTED_PROXIES", 1, 0, 10),
            request_timeout=_float(e, "SAPI_REQUEST_TIMEOUT", 6.0, 0.5, 30.0),
            connect_timeout=_float(e, "SAPI_CONNECT_TIMEOUT", 3.0, 0.5, 15.0),
            max_redirects=_int(e, "SAPI_MAX_REDIRECTS", 5, 0, 10),
            max_download_bytes=_int(e, "SAPI_MAX_DOWNLOAD_BYTES", 8 * 1024 * 1024, 1024),
            max_json_bytes=_int(e, "SAPI_MAX_JSON_BYTES", 1024 * 1024, 1024),
            max_text_chars=_int(e, "SAPI_MAX_TEXT_CHARS", 100_000, 1),
            cache_ttl=_int(e, "SAPI_CACHE_TTL", 300, 0),
            cache_max_entries=_int(e, "SAPI_CACHE_MAX_ENTRIES", 256, 1),
            cache_max_value_bytes=_int(e, "SAPI_CACHE_MAX_VALUE_BYTES", 256 * 1024, 1),
            max_image_pixels=_int(e, "SAPI_MAX_IMAGE_PIXELS", 20_000_000, 1_000_000),
            max_image_bytes=_int(e, "SAPI_MAX_IMAGE_BYTES", 8 * 1024 * 1024, 1024),
            collage_min=_int(e, "SAPI_COLLAGE_MIN", 2, 1),
            collage_max=_int(e, "SAPI_COLLAGE_MAX", 4, 2),
            qr_default_size=_int(e, "SAPI_QR_DEFAULT_SIZE", 512, 64),
            qr_max_size=_int(e, "SAPI_QR_MAX_SIZE", 1024, 128),
            thumb_max_dim=_int(e, "SAPI_THUMB_MAX_DIM", 2000, 16),
            palette_min=_int(e, "SAPI_PALETTE_MIN", 3, 1),
            palette_max=_int(e, "SAPI_PALETTE_MAX", 8, 2),
            anton_font_path=Path(
                _str(e, "SAPI_ANTON_FONT", str(root / "assets" / "fonts" / "Anton-Regular.ttf"))
            ),
            youtube_key=_opt(e, "YT_KEY"),
            youtube_api_base=_str(e, "SAPI_YT_API_BASE", "https://www.googleapis.com/youtube/v3"),
            youtube_max_results=_int(e, "SAPI_YT_MAX_RESULTS", 25, 1, 50),
            cloudflared_enabled=_bool(e, "SAPI_CLOUDFLARED_ENABLED", False),
            cloudflared_token=_opt(e, "SAPI_CLOUDFLARED_TOKEN"),
            cloudflared_config=_opt(e, "SAPI_CLOUDFLARED_CONFIG") or _default_tunnel_config(),
            roleplay_cdn_index_url=_str(e, "SAPI_ROLEPLAY_CDN_INDEX_URL", "https://cdn.sekaibot.top/roleplay-gifs/api.json"),
            roleplay_cdn_base_url=_str(e, "SAPI_ROLEPLAY_CDN_BASE_URL", "https://cdn.sekaibot.top/roleplay-gifs"),
            roleplay_refresh_interval=_int(e, "SAPI_ROLEPLAY_REFRESH_INTERVAL", 300, 60),
        )


CONFIG = Config.from_env()
