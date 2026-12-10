from __future__ import annotations

import threading
import time
from collections import OrderedDict

from .config import CONFIG


class TTLCache:
    def __init__(self, ttl: int, max_entries: int, max_value_bytes: int):
        self.ttl = ttl
        self.max_entries = max_entries
        self.max_value_bytes = max_value_bytes
        self._data: OrderedDict[str, tuple[float, object]] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: str):
        with self._lock:
            item = self._data.get(key)
            if item is None:
                return None
            expires, value = item
            if expires <= time.monotonic():
                del self._data[key]
                return None
            self._data.move_to_end(key)
            return value

    def set(self, key: str, value, size: int = 0) -> None:
        if size > self.max_value_bytes:
            return
        with self._lock:
            self._data[key] = (time.monotonic() + self.ttl, value)
            self._data.move_to_end(key)
            while len(self._data) > self.max_entries:
                self._data.popitem(last=False)

    def size(self) -> int:
        with self._lock:
            return len(self._data)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


cache = TTLCache(CONFIG.cache_ttl, CONFIG.cache_max_entries, CONFIG.cache_max_value_bytes)
