from __future__ import annotations

import random
import threading
import time
from dataclasses import dataclass

from core.config import CONFIG
from core.errors import APIError
from core.http import fetch_json


@dataclass(frozen=True)
class CategoryInfo:
    name: str
    count: int

    @property
    def cdn_url(self) -> str:
        return f"{CONFIG.roleplay_cdn_base_url}/{self.name}/"

    def gif_url(self, number: int) -> str:
        return f"{self.cdn_url}{number}.gif"


class RoleplayIndex:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._categories: dict[str, CategoryInfo] = {}
        self._last_refresh: float = 0.0
        self._refresh_thread: threading.Thread | None = None

    def start_background_refresh(self) -> None:
        if self._refresh_thread is None or not self._refresh_thread.is_alive():
            self._refresh_thread = threading.Thread(target=self._refresh_loop, daemon=True)
            self._refresh_thread.start()

    def _refresh_loop(self) -> None:
        while True:
            time.sleep(CONFIG.roleplay_refresh_interval)
            try:
                self.refresh()
            except Exception:
                pass

    def refresh(self) -> None:
        try:
            data = fetch_json(CONFIG.roleplay_cdn_index_url)
        except APIError as exc:
            if exc.status == 502:
                raise APIError(503, "index_unavailable", "Roleplay GIF index is temporarily unavailable.") from exc
            raise
        if not isinstance(data, dict):
            raise APIError(502, "upstream_error", "CDN index has invalid format.")
        categories: dict[str, CategoryInfo] = {}
        for name, count in data.items():
            if not isinstance(name, str) or not isinstance(count, int) or count <= 0:
                raise APIError(502, "upstream_error", "CDN index contains invalid category data.")
            categories[name] = CategoryInfo(name=name, count=count)
        if not categories:
            raise APIError(502, "upstream_error", "CDN index contains no categories.")
        with self._lock:
            self._categories = categories
            self._last_refresh = time.monotonic()

    def get_categories(self) -> dict[str, CategoryInfo]:
        with self._lock:
            if not self._categories:
                self.refresh()
            return dict(self._categories)

    def get_category(self, name: str) -> CategoryInfo:
        categories = self.get_categories()
        if name not in categories:
            raise APIError(404, "category_not_found", f"Category '{name}' not found.", category=name)
        return categories[name]

    def random_category(self) -> CategoryInfo:
        categories = self.get_categories()
        return random.choice(list(categories.values()))

    def is_ready(self) -> bool:
        with self._lock:
            return bool(self._categories)


roleplay_index = RoleplayIndex()


def ensure_index_ready() -> None:
    if not roleplay_index.is_ready():
        try:
            roleplay_index.refresh()
        except APIError:
            raise
        except Exception as exc:
            raise APIError(503, "index_unavailable", "Roleplay GIF index is temporarily unavailable.") from exc


def list_categories() -> dict[str, int]:
    ensure_index_ready()
    categories = roleplay_index.get_categories()
    return {name: info.count for name, info in categories.items()}


def get_category_info(name: str) -> dict:
    ensure_index_ready()
    info = roleplay_index.get_category(name)
    return {"category": info.name, "count": info.count, "cdn_url": info.cdn_url}


def get_random_gif(category: str | None = None) -> dict:
    ensure_index_ready()
    if category:
        info = roleplay_index.get_category(category)
    else:
        info = roleplay_index.random_category()
    number = random.randint(1, info.count)
    return {"category": info.name, "url": info.gif_url(number)}


def get_specific_gif(category: str, number: int) -> dict:
    ensure_index_ready()
    info = roleplay_index.get_category(category)
    if number < 1 or number > info.count:
        raise APIError(404, "gif_not_found", f"GIF #{number} not found in category '{category}'.", category=category, number=number)
    return {"category": info.name, "number": number, "url": info.gif_url(number)}
