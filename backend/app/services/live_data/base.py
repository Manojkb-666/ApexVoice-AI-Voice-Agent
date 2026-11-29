"""
ApexVoice Phase 8 – Live Data Source Base Architecture
======================================================
Defines the shared schema, cache, and adapter contract used by all source
adapters (weather, flight-links, hotels, restaurants, movies, airport).

DESIGN PRINCIPLES
-----------------
1. No paid APIs — only genuinely free, zero-credential sources.
2. No scraping against Terms of Service.
3. Every record carries source provenance and freshness metadata.
4. Stale / unavailable data is NEVER presented as current live data.
5. Clear degradation: LIVE_VERIFIED → STATIC_VERIFIED → SAMPLE_REFERENCE → UNAVAILABLE.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
from pydantic import BaseModel, Field

logger = logging.getLogger("voice_agent.live_data")

# ---------------------------------------------------------------------------
# Verification status taxonomy
# ---------------------------------------------------------------------------
LIVE_VERIFIED    = "LIVE_VERIFIED"      # Actually fetched live from an open source right now
STATIC_VERIFIED  = "STATIC_VERIFIED"   # Verified from official source; unlikely to change soon
SAMPLE_REFERENCE = "SAMPLE_REFERENCE"  # Approximate/illustrative only; must check official source
NEEDS_REVIEW     = "NEEDS_REVIEW"      # Was verified but freshness window has expired
UNAVAILABLE      = "UNAVAILABLE"       # Source returned error or is structurally inaccessible
EXPIRED          = "EXPIRED"           # Explicitly known to be outdated


class DataRecord(BaseModel):
    """Canonical output record for every live-data adapter response."""
    source_name: str
    source_url: str
    data_category: str                       # "weather", "flight", "hotel", "restaurant", "movie", "airport"
    is_live: bool                            # True only when fetched live in this request
    verification_status: str = SAMPLE_REFERENCE
    retrieved_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    last_verified_at: Optional[str] = None  # ISO-8601 timestamp when this record was last confirmed
    cache_hit: bool = False
    data: Dict[str, Any] = Field(default_factory=dict)
    booking_links: List[Dict[str, str]] = Field(default_factory=list)
    fallback_message: Optional[str] = None  # Set when data is unavailable; Ava reads this to the user


class SourceUnavailableRecord(DataRecord):
    """Returned whenever a live source call fails; Ava reads fallback_message."""
    is_live: bool = False
    verification_status: str = UNAVAILABLE
    cache_hit: bool = False


# ---------------------------------------------------------------------------
# Simple in-process TTL cache (no external Redis, no paid infra)
# ---------------------------------------------------------------------------
class _TTLCache:
    """Thread-safe in-process cache with per-key TTL (seconds)."""

    def __init__(self) -> None:
        self._store: Dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> Optional[Any]:
        if key not in self._store:
            return None
        expires_at, value = self._store[key]
        if time.monotonic() > expires_at:
            del self._store[key]
            return None
        return value

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        self._store[key] = (time.monotonic() + ttl_seconds, value)

    def invalidate(self, key: str) -> None:
        self._store.pop(key, None)

    def clear(self) -> None:
        self._store.clear()


live_data_cache = _TTLCache()

# Default TTL seconds per data category
CACHE_TTL = {
    "weather":    900,     # 15 min — changes slowly enough for voice context
    "flight":     300,     # 5 min  — flight-status can change rapidly
    "airport":    3600,    # 1 hour — terminal/transport info is very stable
    "hotel":      3600,    # 1 hour — availability APIs not used; links only
    "restaurant": 7200,    # 2 hours
    "movie":      3600,    # 1 hour
    "general":    86400,   # 24 hours — static city facts
}

# ---------------------------------------------------------------------------
# Base adapter
# ---------------------------------------------------------------------------
TIMEOUT_SECONDS = 6.0   # Maximum time to wait for any external call
MAX_RETRIES     = 1     # Retry once on transient failure, then degrade


class BaseSourceAdapter(ABC):
    """
    Abstract adapter that all live-data sources implement.

    Subclasses override `_fetch(...)` with the actual HTTP call.
    The base class handles caching, timeouts, retries and degradation.
    """

    category: str = "general"
    source_name: str = "Unknown"
    source_url: str = ""

    def __init__(self) -> None:
        self._client = httpx.AsyncClient(timeout=TIMEOUT_SECONDS, follow_redirects=True)

    async def fetch(self, cache_key: str, ttl: Optional[int] = None, **kwargs) -> DataRecord:
        """Public entry point with caching, retry and graceful degradation."""
        effective_ttl = ttl if ttl is not None else CACHE_TTL.get(self.category, 3600)
        full_key = f"{self.category}:{cache_key}"

        cached = live_data_cache.get(full_key)
        if cached is not None:
            rec = cached
            rec.cache_hit = True
            return rec

        last_error = None
        for attempt in range(MAX_RETRIES + 1):
            try:
                record = await asyncio.wait_for(self._fetch(**kwargs), timeout=TIMEOUT_SECONDS)
                live_data_cache.set(full_key, record, effective_ttl)
                return record
            except asyncio.TimeoutError:
                last_error = "timeout"
                logger.warning(f"[{self.source_name}] Timeout on attempt {attempt + 1}")
            except httpx.HTTPStatusError as exc:
                last_error = f"HTTP {exc.response.status_code}"
                logger.warning(f"[{self.source_name}] HTTP error {exc.response.status_code}")
                break  # Non-transient — don't retry
            except Exception as exc:
                last_error = str(exc)
                logger.warning(f"[{self.source_name}] Error attempt {attempt + 1}: {exc}")

        # All attempts exhausted — return structured unavailable record
        return self._unavailable(reason=last_error or "unknown error")

    @abstractmethod
    async def _fetch(self, **kwargs) -> DataRecord:
        """Subclasses implement the actual HTTP call here."""
        ...

    def _unavailable(self, reason: str = "") -> DataRecord:
        return DataRecord(
            source_name=self.source_name,
            source_url=self.source_url,
            data_category=self.category,
            is_live=False,
            verification_status=UNAVAILABLE,
            fallback_message=(
                f"Live information from {self.source_name} is currently unavailable"
                + (f" ({reason})" if reason else "") + ". "
                "Please check the official website for the latest details."
            ),
        )

    @staticmethod
    def _make_key(*parts: str) -> str:
        return hashlib.md5(":".join(str(p) for p in parts).encode()).hexdigest()[:16]

    async def close(self) -> None:
        await self._client.aclose()
