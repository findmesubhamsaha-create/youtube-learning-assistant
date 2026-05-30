"""
Transcript extraction service.

youtube-transcript-api is a synchronous library.  All network calls are
delegated to module-level sync helpers (_fetch_transcript_sync,
_fetch_metadata_sync) that run via asyncio.to_thread(), keeping the event loop
unblocked.  These helpers are module-level — not methods — so unit tests can
patch them directly without touching asyncio.to_thread.

API compatibility
-----------------
Requires youtube-transcript-api >= 1.0 (tested with 1.2.4).

v1.x renamed the top-level methods:
  list_transcripts(video_id)  →  list(video_id)        # returns iterable TranscriptList
  transcript.fetch()          →  fetch(video_id, ...)   # class-method; returns FetchedTranscript

v1.x response structure:
  FetchedTranscript is iterable; each element is a FetchedTranscriptSnippet with
  .text (str), .start (float), .duration (float) attributes (not a plain dict).
  FetchedTranscript itself carries .language, .language_code, .is_generated.
"""

import asyncio
import re
from typing import Any
from urllib.parse import parse_qs, urlparse

import structlog
from pydantic import BaseModel

from app.config import Settings
from app.core.cache import CacheStats, InMemoryTTLCache
from app.exceptions import (
    InvalidYouTubeUrl,
    TranscriptDisabled,
    TranscriptError,
    TranscriptNotAvailable,
    VideoNotFound,
)

log = structlog.get_logger(__name__)

# Compiled once — also used by extract_video_id to accept raw IDs directly
_VIDEO_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{11}$")

# Number of characters shown in the test-endpoint preview
TRANSCRIPT_PREVIEW_CHARS = 500


# ── Pydantic models ────────────────────────────────────────────────────────────


class TranscriptResult(BaseModel):
    video_id: str
    language: str
    language_code: str
    text: str
    char_count: int
    segment_count: int
    is_generated: bool
    is_truncated: bool


class LanguageInfo(BaseModel):
    language: str
    language_code: str
    is_generated: bool


class TranscriptMetadata(BaseModel):
    video_id: str
    available_languages: list[LanguageInfo]


class TranscriptCacheStatsResponse(BaseModel):
    result_cache: CacheStats
    metadata_cache: CacheStats


# ── URL parsing ────────────────────────────────────────────────────────────────


def _parse_video_id(url_or_id: str) -> str:
    """Extract the 11-character video ID from a YouTube URL or raw ID.

    Supported formats:
        - https://www.youtube.com/watch?v=VIDEO_ID[&extra_params]
        - https://youtu.be/VIDEO_ID[?si=...]
        - https://www.youtube.com/embed/VIDEO_ID
        - https://m.youtube.com/watch?v=VIDEO_ID
        - raw 11-character video ID (letters, digits, ``-``, ``_``)

    Raises:
        InvalidYouTubeUrl: If no valid video ID can be extracted.
    """
    value = url_or_id.strip()

    # Fast path: raw 11-char ID
    if _VIDEO_ID_RE.match(value):
        return value

    # Ensure urlparse gets a scheme so netloc is populated reliably
    if not value.startswith(("http://", "https://")):
        value = "https://" + value

    try:
        parsed = urlparse(value)
    except Exception as exc:
        raise InvalidYouTubeUrl(
            f"Cannot parse as a URL: {url_or_id!r}",
            code="INVALID_YOUTUBE_URL",
        ) from exc

    # Normalise subdomain prefixes
    netloc = parsed.netloc.lower()
    for prefix in ("www.", "m."):
        if netloc.startswith(prefix):
            netloc = netloc[len(prefix):]
            break

    if netloc == "youtu.be":
        # Path: /VIDEO_ID  (query holds ?si=... etc.)
        video_id = parsed.path.lstrip("/")
        if _VIDEO_ID_RE.match(video_id):
            return video_id

    if netloc == "youtube.com":
        path = parsed.path

        # /watch?v=VIDEO_ID
        if path == "/watch":
            ids = parse_qs(parsed.query).get("v", [])
            if ids and _VIDEO_ID_RE.match(ids[0]):
                return ids[0]

        # /embed/VIDEO_ID
        if path.startswith("/embed/"):
            video_id = path[len("/embed/"):].split("/")[0]
            if _VIDEO_ID_RE.match(video_id):
                return video_id

    raise InvalidYouTubeUrl(
        f"Cannot extract a valid YouTube video ID from: {url_or_id!r}",
        code="INVALID_YOUTUBE_URL",
    )


# ── Synchronous fetch helpers ──────────────────────────────────────────────────
# These are module-level functions rather than methods so that tests can patch
# them without mocking asyncio.to_thread.


_ENGLISH_CODES: frozenset[str] = frozenset({"en", "en-US", "en-GB", "en-AU", "en-CA"})


def _fetch_transcript_sync(
    video_id: str,
) -> tuple[list[dict[str, Any]], str, str, bool]:
    """Fetch transcript entries and language info for one video.

    Blocking — intended to be called via ``asyncio.to_thread()``.

    Uses the youtube-transcript-api v1.x API (instance methods — must instantiate first):
        ytt_api = YouTubeTranscriptApi()
        ytt_api.list(video_id)             → TranscriptList (iterable)
        ytt_api.fetch(video_id, languages) → FetchedTranscript (iterable)

    Returns:
        ``(entries, language_name, language_code, is_generated)``
        where each entry is ``{"text": str, "start": float, "duration": float}``.

    Raises:
        TranscriptDisabled, VideoNotFound, TranscriptNotAvailable, TranscriptError
    """
    # Deferred import so tests that patch this function never need the library
    from youtube_transcript_api import (  # type: ignore[import-untyped]
        TranscriptsDisabled,
        VideoUnavailable,
        YouTubeTranscriptApi,
    )

    ytt_api = YouTubeTranscriptApi()

    # ── 1. List available transcripts to discover language codes ──────────────
    try:
        available = list(ytt_api.list(video_id))
    except TranscriptsDisabled as exc:
        raise TranscriptDisabled(
            "Transcripts are disabled for this video.",
            code="TRANSCRIPT_DISABLED",
            detail=str(exc),
        ) from exc
    except VideoUnavailable as exc:
        raise VideoNotFound(
            "The video could not be found or is unavailable.",
            code="VIDEO_NOT_FOUND",
            detail=str(exc),
        ) from exc
    except Exception as exc:
        # Covers TooManyRequests, network errors, and unexpected exceptions
        raise TranscriptNotAvailable(
            "Could not retrieve the transcript list.",
            code="TRANSCRIPT_NOT_AVAILABLE",
            detail=str(exc),
        ) from exc

    if not available:
        raise TranscriptNotAvailable(
            "No transcripts are available for this video.",
            code="TRANSCRIPT_NOT_AVAILABLE",
        )

    # ── 2. Prefer English; fall back to the first available language ──────────
    selected = next(
        (t for t in available if t.language_code in _ENGLISH_CODES),
        available[0],
    )

    # ── 3. Fetch content via the instance method ─────────────────────────────
    try:
        fetched = ytt_api.fetch(video_id, languages=[selected.language_code])
    except Exception as exc:
        raise TranscriptNotAvailable(
            "Failed to download the transcript.",
            code="TRANSCRIPT_NOT_AVAILABLE",
            detail=str(exc),
        ) from exc

    # ── 4. Normalise snippet objects to dicts (preserves TranscriptService interface)
    # v1.x yields FetchedTranscriptSnippet objects with .text/.start/.duration attrs
    entries: list[dict[str, Any]] = [
        {"text": snippet.text, "start": snippet.start, "duration": snippet.duration}
        for snippet in fetched
    ]

    return entries, fetched.language, fetched.language_code, fetched.is_generated


def _fetch_metadata_sync(video_id: str) -> list[dict[str, Any]]:
    """List available transcript languages without downloading content.

    Blocking — intended to be called via ``asyncio.to_thread()``.
    Uses ytt_api.list() — instance method in v1.x; must instantiate first.

    Returns:
        List of ``{language, language_code, is_generated}`` dicts.
    """
    from youtube_transcript_api import (  # type: ignore[import-untyped]
        TranscriptsDisabled,
        VideoUnavailable,
        YouTubeTranscriptApi,
    )

    ytt_api = YouTubeTranscriptApi()

    try:
        transcript_list = ytt_api.list(video_id)
    except TranscriptsDisabled as exc:
        raise TranscriptDisabled(
            "Transcripts are disabled for this video.",
            code="TRANSCRIPT_DISABLED",
        ) from exc
    except VideoUnavailable as exc:
        raise VideoNotFound(
            "The video could not be found or is unavailable.",
            code="VIDEO_NOT_FOUND",
        ) from exc
    except Exception as exc:
        raise TranscriptNotAvailable(
            "Could not retrieve transcript metadata.",
            code="TRANSCRIPT_NOT_AVAILABLE",
            detail=str(exc),
        ) from exc

    return [
        {
            "language": t.language,
            "language_code": t.language_code,
            "is_generated": t.is_generated,
        }
        for t in transcript_list
    ]


# ── Singleton factory ──────────────────────────────────────────────────────────
# A single TranscriptService instance persists for the lifetime of the process so
# that the in-memory caches accumulate hits across requests.  Tests reset this via
# the _reset_transcript_service fixture so each test gets fresh caches.

_service_instance: "TranscriptService | None" = None


def get_transcript_service(settings: Settings) -> "TranscriptService":
    """Return the process-level singleton TranscriptService.

    Creates the instance on first call.  All endpoints should use this function
    rather than constructing TranscriptService directly, so that the caches are
    shared across requests.
    """
    global _service_instance
    if _service_instance is None:
        _service_instance = TranscriptService(settings)
    return _service_instance


# ── Service ────────────────────────────────────────────────────────────────────


class TranscriptService:
    """Extracts YouTube video transcripts as plain text.

    All I/O runs in the thread pool via ``asyncio.to_thread()``; this class
    has no blocking code in its async methods.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        ttl = settings.transcript_cache_ttl_seconds
        self._result_cache: InMemoryTTLCache[TranscriptResult] = InMemoryTTLCache(
            ttl, "transcript_result"
        )
        self._metadata_cache: InMemoryTTLCache[TranscriptMetadata] = InMemoryTTLCache(
            ttl, "transcript_metadata"
        )

    def get_cache_stats(self) -> TranscriptCacheStatsResponse:
        """Return hit/miss statistics for both in-process caches."""
        return TranscriptCacheStatsResponse(
            result_cache=self._result_cache.stats,
            metadata_cache=self._metadata_cache.stats,
        )

    async def extract_video_id(self, url: str) -> str:
        """Return the 11-character video ID from a YouTube URL or raw ID.

        URL parsing is pure CPU work — no I/O or thread dispatch needed.

        Raises:
            InvalidYouTubeUrl: If the string does not contain a valid video ID.
        """
        return _parse_video_id(url)

    async def get_transcript(self, video_id: str) -> TranscriptResult:
        """Return the transcript for the given video ID, using the cache when possible.

        The returned text is capped at ``settings.max_transcript_chars``.

        Raises:
            TranscriptNotAvailable, TranscriptDisabled, VideoNotFound, TranscriptError
        """
        cached = self._result_cache.get(video_id)
        if cached is not None:
            log.info("transcript_cache_hit", video_id=video_id)
            return cached

        log.info("transcript_request_start", video_id=video_id)

        try:
            entries, language, language_code, is_generated = await asyncio.to_thread(
                _fetch_transcript_sync, video_id
            )
        except TranscriptError:
            log.warning("transcript_request_failed", video_id=video_id)
            raise

        raw_text = " ".join(entry["text"] for entry in entries)
        cap = self._settings.max_transcript_chars
        is_truncated = len(raw_text) > cap
        text = raw_text[:cap] if is_truncated else raw_text

        log.info(
            "transcript_request_success",
            video_id=video_id,
            language_code=language_code,
            char_count=len(text),
            segment_count=len(entries),
            is_truncated=is_truncated,
        )

        result = TranscriptResult(
            video_id=video_id,
            language=language,
            language_code=language_code,
            text=text,
            char_count=len(text),
            segment_count=len(entries),
            is_generated=is_generated,
            is_truncated=is_truncated,
        )
        self._result_cache.set(video_id, result)
        return result

    async def get_transcript_metadata(self, video_id: str) -> TranscriptMetadata:
        """Return available transcript languages without downloading content.

        Uses the metadata cache when possible.

        Raises:
            TranscriptNotAvailable, TranscriptDisabled, VideoNotFound, TranscriptError
        """
        cached_meta = self._metadata_cache.get(video_id)
        if cached_meta is not None:
            log.info("transcript_metadata_cache_hit", video_id=video_id)
            return cached_meta

        log.info("transcript_metadata_request_start", video_id=video_id)

        try:
            lang_dicts = await asyncio.to_thread(_fetch_metadata_sync, video_id)
        except TranscriptError:
            log.warning("transcript_request_failed", video_id=video_id)
            raise

        metadata = TranscriptMetadata(
            video_id=video_id,
            available_languages=[
                LanguageInfo(
                    language=d["language"],
                    language_code=d["language_code"],
                    is_generated=d["is_generated"],
                )
                for d in lang_dicts
            ],
        )
        self._metadata_cache.set(video_id, metadata)
        return metadata
