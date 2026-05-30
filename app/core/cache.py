"""
Generic in-memory TTL cache.

Designed to be swap-friendly: the CacheStats model and the InMemoryTTLCache
interface are the stable contract.  Replacing this with a Redis backend in a
future phase only requires a new class that satisfies the same API.

Thread safety: all cache operations are expected to run in the asyncio event
loop thread.  asyncio.to_thread() callers must not access the cache directly —
only the async layer (TranscriptService) reads and writes the cache.

TTL semantics: TTL <= 0 disables caching (get() always misses, set() is a
no-op).  This lets callers turn off caching via configuration without any
conditional logic at the call site.
"""

import time
from typing import Generic, TypeVar

import structlog
from pydantic import BaseModel

log = structlog.get_logger(__name__)

T = TypeVar("T")


class CacheStats(BaseModel):
    entries: int
    hits: int
    misses: int
    ttl_seconds: int
    hit_rate: float


class InMemoryTTLCache(Generic[T]):
    """In-process key/value cache with per-entry TTL expiry.

    Usage::

        cache: InMemoryTTLCache[MyModel] = InMemoryTTLCache(ttl_seconds=3600, name="my_cache")
        cache.set("key", value)
        result = cache.get("key")   # None after TTL expires
    """

    def __init__(self, ttl_seconds: int, name: str = "cache") -> None:
        self._ttl = ttl_seconds
        self._name = name
        self._store: dict[str, tuple[T, float]] = {}
        self._hits = 0
        self._misses = 0

    # ── Public API ─────────────────────────────────────────────────────────────

    def get(self, key: str) -> T | None:
        """Return the cached value, or None on miss / expiry / disabled TTL."""
        if self._ttl <= 0:
            self._misses += 1
            return None

        entry = self._store.get(key)
        if entry is None:
            self._misses += 1
            log.debug("cache_miss", cache=self._name, key=key)
            return None

        value, expiry = entry
        if time.monotonic() > expiry:
            del self._store[key]
            self._misses += 1
            log.debug("cache_expired", cache=self._name, key=key)
            return None

        self._hits += 1
        log.debug("cache_hit", cache=self._name, key=key)
        return value

    def set(self, key: str, value: T) -> None:
        """Store value under key.  No-op when TTL <= 0."""
        if self._ttl <= 0:
            return
        self._store[key] = (value, time.monotonic() + self._ttl)
        log.debug("cache_set", cache=self._name, key=key, ttl_seconds=self._ttl)

    def clear(self) -> None:
        """Remove all entries and reset hit/miss counters."""
        self._store.clear()
        self._hits = 0
        self._misses = 0

    def evict_expired(self) -> int:
        """Proactively remove expired entries. Returns the eviction count."""
        now = time.monotonic()
        expired = [k for k, (_, exp) in self._store.items() if exp <= now]
        for k in expired:
            del self._store[k]
        return len(expired)

    @property
    def stats(self) -> CacheStats:
        """Return a snapshot of current statistics (triggers expiry eviction)."""
        self.evict_expired()
        total = self._hits + self._misses
        return CacheStats(
            entries=len(self._store),
            hits=self._hits,
            misses=self._misses,
            ttl_seconds=self._ttl,
            hit_rate=round(self._hits / total, 3) if total > 0 else 0.0,
        )
