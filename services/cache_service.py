"""Caching service backed by Amazon ElastiCache Redis with local TTL fallback."""

from __future__ import annotations

import json
import threading
import time
from typing import Any

from config import Config

try:
    import redis  # type: ignore
except ImportError:
    redis = None


class _LocalTTLCache:
    """Thread-safe in-memory TTL cache mimicking Redis behavior in local dev."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[float, str]] = {}
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> Any | None:
        with self._lock:
            entry = self._store.get(key)
            if not entry:
                self.misses += 1
                return None
            expires_at, payload = entry
            if time.time() > expires_at:
                del self._store[key]
                self.misses += 1
                return None
            self.hits += 1
            return json.loads(payload)

    def set(self, key: str, value: Any, ttl: int) -> None:
        with self._lock:
            self._store[key] = (time.time() + ttl, json.dumps(value, default=str))

    def delete_prefix(self, prefix: str) -> None:
        with self._lock:
            keys = [k for k in self._store if k.startswith(prefix)]
            for k in keys:
                del self._store[k]

    def count(self) -> int:
        with self._lock:
            now = time.time()
            expired = [k for k, (exp, _) in self._store.items() if now > exp]
            for k in expired:
                del self._store[k]
            return len(self._store)


class CacheService:
    """Unified cache interface supporting ElastiCache Redis and local fallback."""

    def __init__(self) -> None:
        self._local = _LocalTTLCache()
        self._redis_client = None
        self._redis_hits = 0
        self._redis_misses = 0

        if Config.USE_REDIS and redis is not None:
            try:
                client = redis.Redis(
                    host=Config.REDIS_HOST,
                    port=Config.REDIS_PORT,
                    password=Config.REDIS_PASSWORD,
                    ssl=Config.REDIS_SSL,
                    decode_responses=True,
                    socket_connect_timeout=2,
                )
                client.ping()
                self._redis_client = client
            except Exception:
                self._redis_client = None

    def get(self, key: str) -> Any | None:
        if self._redis_client is not None:
            try:
                raw = self._redis_client.get(key)
                if raw is None:
                    self._redis_misses += 1
                    return None
                self._redis_hits += 1
                return json.loads(raw)
            except Exception:
                pass
        return self._local.get(key)

    def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        ttl_sec = ttl if ttl is not None else Config.CACHE_TTL_SECONDS
        if self._redis_client is not None:
            try:
                self._redis_client.setex(key, ttl_sec, json.dumps(value, default=str))
                return
            except Exception:
                pass
        self._local.set(key, value, ttl_sec)

    def invalidate_prefix(self, prefix: str) -> None:
        if self._redis_client is not None:
            try:
                for key in self._redis_client.scan_iter(f"{prefix}*"):
                    self._redis_client.delete(key)
            except Exception:
                pass
        self._local.delete_prefix(prefix)

    def stats(self) -> dict[str, Any]:
        if self._redis_client is not None:
            try:
                keys = self._redis_client.dbsize()
            except Exception:
                keys = 0
            return {
                "backend": "Amazon ElastiCache Redis",
                "mode": "cloud",
                "host": Config.REDIS_HOST,
                "hits": self._redis_hits,
                "misses": self._redis_misses,
                "active_keys": keys,
                "ttl_seconds": Config.CACHE_TTL_SECONDS,
            }
        return {
            "backend": "Local In-Memory Cache (ElastiCache Fallback)",
            "mode": "local",
            "host": "localhost (in-process)",
            "hits": self._local.hits,
            "misses": self._local.misses,
            "active_keys": self._local.count(),
            "ttl_seconds": Config.CACHE_TTL_SECONDS,
        }


cache_service = CacheService()
