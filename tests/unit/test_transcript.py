"""
Unit tests for app.core.transcript.

_fetch_transcript_sync and _fetch_metadata_sync are patched at the module level
so tests never import youtube-transcript-api and asyncio.to_thread calls the mock
directly inside the thread pool (MagicMock is callable and thread-safe for reads).

Cache notes
-----------
- settings.transcript_cache_ttl_seconds = 0 in the default fixture disables caching
  for all existing tests, so they behave identically to pre-cache code.
- _reset_transcript_service (autouse) resets the module-level singleton before each
  test so caches never leak state across tests.
- TestTranscriptCaching uses TTL > 0 and tests hit/miss/store behaviour explicitly.
"""

from unittest.mock import MagicMock, patch

import pytest

from app.core.transcript import (
    TranscriptCacheStatsResponse,
    TranscriptMetadata,
    TranscriptResult,
    TranscriptService,
    _parse_video_id,
)
from app.exceptions import (
    InvalidYouTubeUrl,
    TranscriptDisabled,
    TranscriptNotAvailable,
    VideoNotFound,
)


# ── Fixtures ───────────────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def _reset_transcript_service() -> None:
    """Reset the module-level singleton before every test.

    Without this, a TranscriptService created in one test would persist into the
    next, carrying over cache state and possibly stale settings.
    """
    import app.core.transcript as _t

    _t._service_instance = None


@pytest.fixture
def settings() -> MagicMock:
    s = MagicMock()
    s.max_transcript_chars = 50_000
    # TTL=0 disables caching so existing tests are unaffected by the cache layer
    s.transcript_cache_ttl_seconds = 0
    return s


@pytest.fixture
def service(settings: MagicMock) -> TranscriptService:
    return TranscriptService(settings)


# ── Shared test data ───────────────────────────────────────────────────────────

_SAMPLE_ENTRIES = [
    {"text": "Hello world", "start": 0.0, "duration": 2.0},
    {"text": "How are you today", "start": 2.0, "duration": 3.0},
    {"text": "This is a test", "start": 5.0, "duration": 2.5},
]

_SAMPLE_FETCH_RESULT = (_SAMPLE_ENTRIES, "English", "en", False)


# ── _parse_video_id (unit — no I/O) ───────────────────────────────────────────


class TestParseVideoId:
    def test_raw_11_char_id(self) -> None:
        assert _parse_video_id("dQw4w9WgXcQ") == "dQw4w9WgXcQ"

    def test_watch_url(self) -> None:
        assert _parse_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"

    def test_watch_url_extra_params(self) -> None:
        url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=42s&feature=share"
        assert _parse_video_id(url) == "dQw4w9WgXcQ"

    def test_short_url(self) -> None:
        assert _parse_video_id("https://youtu.be/dQw4w9WgXcQ") == "dQw4w9WgXcQ"

    def test_short_url_with_si_param(self) -> None:
        assert _parse_video_id("https://youtu.be/dQw4w9WgXcQ?si=abc123") == "dQw4w9WgXcQ"

    def test_embed_url(self) -> None:
        assert (
            _parse_video_id("https://www.youtube.com/embed/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
        )

    def test_mobile_url(self) -> None:
        assert (
            _parse_video_id("https://m.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
        )

    def test_url_without_scheme(self) -> None:
        # Should be normalised to https:// internally
        assert _parse_video_id("youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"

    def test_video_id_with_dash_underscore(self) -> None:
        # IDs can contain - and _
        assert _parse_video_id("ab-cd_EFGHI") == "ab-cd_EFGHI"

    def test_non_youtube_domain_raises(self) -> None:
        with pytest.raises(InvalidYouTubeUrl):
            _parse_video_id("https://vimeo.com/watch?v=dQw4w9WgXcQ")

    def test_empty_string_raises(self) -> None:
        with pytest.raises(InvalidYouTubeUrl):
            _parse_video_id("")

    def test_random_text_raises(self) -> None:
        with pytest.raises(InvalidYouTubeUrl):
            _parse_video_id("this is not a url or video id")

    def test_short_id_raises(self) -> None:
        # 10 chars is one too few
        with pytest.raises(InvalidYouTubeUrl):
            _parse_video_id("dQw4w9WgXc")

    def test_long_id_raises(self) -> None:
        # 12 chars is one too many
        with pytest.raises(InvalidYouTubeUrl):
            _parse_video_id("dQw4w9WgXcQQ")


# ── TranscriptService.extract_video_id ────────────────────────────────────────


class TestExtractVideoId:
    """Async wrapper around _parse_video_id — mirrors a subset of ParseVideoId."""

    async def test_watch_url(self, service: TranscriptService) -> None:
        vid = await service.extract_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        assert vid == "dQw4w9WgXcQ"

    async def test_short_url(self, service: TranscriptService) -> None:
        vid = await service.extract_video_id("https://youtu.be/dQw4w9WgXcQ")
        assert vid == "dQw4w9WgXcQ"

    async def test_raw_id_passthrough(self, service: TranscriptService) -> None:
        vid = await service.extract_video_id("dQw4w9WgXcQ")
        assert vid == "dQw4w9WgXcQ"

    async def test_invalid_raises(self, service: TranscriptService) -> None:
        with pytest.raises(InvalidYouTubeUrl):
            await service.extract_video_id("https://not-youtube.com/v=abc")


# ── TranscriptService.get_transcript ──────────────────────────────────────────


class TestGetTranscript:
    async def test_successful_fetch_returns_result(self, service: TranscriptService) -> None:
        with patch(
            "app.core.transcript._fetch_transcript_sync",
            return_value=_SAMPLE_FETCH_RESULT,
        ):
            result = await service.get_transcript("dQw4w9WgXcQ")

        assert isinstance(result, TranscriptResult)
        assert result.video_id == "dQw4w9WgXcQ"
        assert result.language == "English"
        assert result.language_code == "en"
        assert result.is_generated is False
        assert result.is_truncated is False

    async def test_text_joins_segments(self, service: TranscriptService) -> None:
        with patch(
            "app.core.transcript._fetch_transcript_sync",
            return_value=_SAMPLE_FETCH_RESULT,
        ):
            result = await service.get_transcript("dQw4w9WgXcQ")

        assert "Hello world" in result.text
        assert "How are you today" in result.text
        assert "This is a test" in result.text

    async def test_segment_count(self, service: TranscriptService) -> None:
        with patch(
            "app.core.transcript._fetch_transcript_sync",
            return_value=_SAMPLE_FETCH_RESULT,
        ):
            result = await service.get_transcript("dQw4w9WgXcQ")

        assert result.segment_count == len(_SAMPLE_ENTRIES)

    async def test_char_count_matches_text_length(self, service: TranscriptService) -> None:
        with patch(
            "app.core.transcript._fetch_transcript_sync",
            return_value=_SAMPLE_FETCH_RESULT,
        ):
            result = await service.get_transcript("dQw4w9WgXcQ")

        assert result.char_count == len(result.text)

    async def test_truncation_when_over_limit(self, service: TranscriptService) -> None:
        service._settings.max_transcript_chars = 11
        with patch(
            "app.core.transcript._fetch_transcript_sync",
            return_value=_SAMPLE_FETCH_RESULT,
        ):
            result = await service.get_transcript("dQw4w9WgXcQ")

        assert len(result.text) == 11
        assert result.is_truncated is True
        assert result.char_count == 11

    async def test_no_truncation_within_limit(self, service: TranscriptService) -> None:
        with patch(
            "app.core.transcript._fetch_transcript_sync",
            return_value=_SAMPLE_FETCH_RESULT,
        ):
            result = await service.get_transcript("dQw4w9WgXcQ")

        assert result.is_truncated is False

    async def test_generated_transcript_flag(self, service: TranscriptService) -> None:
        with patch(
            "app.core.transcript._fetch_transcript_sync",
            return_value=(_SAMPLE_ENTRIES, "English (auto-generated)", "en", True),
        ):
            result = await service.get_transcript("dQw4w9WgXcQ")

        assert result.is_generated is True

    async def test_transcripts_disabled_raises(self, service: TranscriptService) -> None:
        with patch(
            "app.core.transcript._fetch_transcript_sync",
            side_effect=TranscriptDisabled(
                "Transcripts are disabled.", code="TRANSCRIPT_DISABLED"
            ),
        ):
            with pytest.raises(TranscriptDisabled):
                await service.get_transcript("dQw4w9WgXcQ")

    async def test_video_not_found_raises(self, service: TranscriptService) -> None:
        with patch(
            "app.core.transcript._fetch_transcript_sync",
            side_effect=VideoNotFound("Video unavailable.", code="VIDEO_NOT_FOUND"),
        ):
            with pytest.raises(VideoNotFound):
                await service.get_transcript("dQw4w9WgXcQ")

    async def test_transcript_not_available_raises(self, service: TranscriptService) -> None:
        with patch(
            "app.core.transcript._fetch_transcript_sync",
            side_effect=TranscriptNotAvailable(
                "No transcript.", code="TRANSCRIPT_NOT_AVAILABLE"
            ),
        ):
            with pytest.raises(TranscriptNotAvailable):
                await service.get_transcript("dQw4w9WgXcQ")


# ── TranscriptService.get_transcript_metadata ─────────────────────────────────


class TestGetTranscriptMetadata:
    _MOCK_LANGS = [
        {"language": "English", "language_code": "en", "is_generated": False},
        {"language": "Spanish", "language_code": "es", "is_generated": True},
    ]

    async def test_returns_metadata(self, service: TranscriptService) -> None:
        with patch(
            "app.core.transcript._fetch_metadata_sync",
            return_value=self._MOCK_LANGS,
        ):
            meta = await service.get_transcript_metadata("dQw4w9WgXcQ")

        assert isinstance(meta, TranscriptMetadata)
        assert meta.video_id == "dQw4w9WgXcQ"
        assert len(meta.available_languages) == 2

    async def test_language_fields_populated(self, service: TranscriptService) -> None:
        with patch(
            "app.core.transcript._fetch_metadata_sync",
            return_value=self._MOCK_LANGS,
        ):
            meta = await service.get_transcript_metadata("dQw4w9WgXcQ")

        en = meta.available_languages[0]
        assert en.language == "English"
        assert en.language_code == "en"
        assert en.is_generated is False

        es = meta.available_languages[1]
        assert es.is_generated is True

    async def test_transcripts_disabled_raises(self, service: TranscriptService) -> None:
        with patch(
            "app.core.transcript._fetch_metadata_sync",
            side_effect=TranscriptDisabled("Disabled.", code="TRANSCRIPT_DISABLED"),
        ):
            with pytest.raises(TranscriptDisabled):
                await service.get_transcript_metadata("dQw4w9WgXcQ")

    async def test_video_not_found_raises(self, service: TranscriptService) -> None:
        with patch(
            "app.core.transcript._fetch_metadata_sync",
            side_effect=VideoNotFound("Not found.", code="VIDEO_NOT_FOUND"),
        ):
            with pytest.raises(VideoNotFound):
                await service.get_transcript_metadata("dQw4w9WgXcQ")


# ── v1.x API compatibility ─────────────────────────────────────────────────────


class TestYouTubeTranscriptApiV1xCompatibility:
    """Verify _fetch_transcript_sync and _fetch_metadata_sync use the v1.x API correctly.

    In v1.x, list() and fetch() are INSTANCE methods (signature: def list(self, video_id)).
    The class must be instantiated before calling them.  Calling them as bare class
    methods (YouTubeTranscriptApi.list(video_id)) passes video_id as self and raises.

    Tests patch youtube_transcript_api directly (not the module-level helpers) to
    assert both the instantiation pattern and the correct call signatures.
    """

    # ── helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _snippet(text: str, start: float = 0.0, duration: float = 2.0) -> MagicMock:
        s = MagicMock()
        s.text = text
        s.start = start
        s.duration = duration
        return s

    @staticmethod
    def _transcript_entry(
        language: str = "English",
        code: str = "en",
        generated: bool = False,
    ) -> MagicMock:
        t = MagicMock()
        t.language = language
        t.language_code = code
        t.is_generated = generated
        return t

    def _fetched(self, snippets: list[MagicMock], language: str = "English", code: str = "en") -> MagicMock:
        f = MagicMock()
        f.language = language
        f.language_code = code
        f.is_generated = False
        f.__iter__ = MagicMock(return_value=iter(snippets))
        return f

    # ── tests ─────────────────────────────────────────────────────────────────

    def test_list_called_not_list_transcripts(self) -> None:
        """`list()` must be called — `list_transcripts()` was removed in v1.x."""
        from app.core.transcript import _fetch_transcript_sync

        entry = self._transcript_entry()
        snippet = self._snippet("Hello")

        with (
            patch(
                "youtube_transcript_api.YouTubeTranscriptApi.list",
                return_value=[entry],
            ) as mock_list,
            patch(
                "youtube_transcript_api.YouTubeTranscriptApi.fetch",
                return_value=self._fetched([snippet]),
            ),
        ):
            _fetch_transcript_sync("dQw4w9WgXcQ")

        mock_list.assert_called_once_with("dQw4w9WgXcQ")

    def test_fetch_instance_method_called_with_language(self) -> None:
        """`fetch()` must be called on the instance with the selected language."""
        from app.core.transcript import _fetch_transcript_sync

        entry = self._transcript_entry("English", "en")
        snippet = self._snippet("Hello")

        with (
            patch(
                "youtube_transcript_api.YouTubeTranscriptApi.list",
                return_value=[entry],
            ),
            patch(
                "youtube_transcript_api.YouTubeTranscriptApi.fetch",
                return_value=self._fetched([snippet]),
            ) as mock_fetch,
        ):
            _fetch_transcript_sync("dQw4w9WgXcQ")

        mock_fetch.assert_called_once_with("dQw4w9WgXcQ", languages=["en"])

    def test_snippet_attributes_used_not_dict_keys(self) -> None:
        """v1.x snippets are objects; .text/.start/.duration attrs must be read."""
        from app.core.transcript import _fetch_transcript_sync

        snippet = self._snippet("Test text", start=1.5, duration=3.0)
        entry = self._transcript_entry()

        with (
            patch(
                "youtube_transcript_api.YouTubeTranscriptApi.list",
                return_value=[entry],
            ),
            patch(
                "youtube_transcript_api.YouTubeTranscriptApi.fetch",
                return_value=self._fetched([snippet]),
            ),
        ):
            entries, _, _, _ = _fetch_transcript_sync("dQw4w9WgXcQ")

        assert entries == [{"text": "Test text", "start": 1.5, "duration": 3.0}]

    def test_language_from_fetched_not_from_list_entry(self) -> None:
        """Language metadata comes from the FetchedTranscript, not the list entry."""
        from app.core.transcript import _fetch_transcript_sync

        entry = self._transcript_entry("English", "en")
        snippet = self._snippet("hi")
        fetched = self._fetched([snippet], language="English (auto-generated)", code="en")
        fetched.is_generated = True

        with (
            patch("youtube_transcript_api.YouTubeTranscriptApi.list", return_value=[entry]),
            patch("youtube_transcript_api.YouTubeTranscriptApi.fetch", return_value=fetched),
        ):
            _, language, language_code, is_generated = _fetch_transcript_sync("dQw4w9WgXcQ")

        # Values come from `fetched`, not `entry`
        assert language == "English (auto-generated)"
        assert language_code == "en"
        assert is_generated is True

    def test_english_preferred_over_other_languages(self) -> None:
        """English transcript must be preferred when multiple languages are available."""
        from app.core.transcript import _fetch_transcript_sync

        # Spanish first in the list, English second
        es = self._transcript_entry("Spanish", "es")
        en = self._transcript_entry("English", "en")
        snippet = self._snippet("Hi")

        with (
            patch("youtube_transcript_api.YouTubeTranscriptApi.list", return_value=[es, en]),
            patch(
                "youtube_transcript_api.YouTubeTranscriptApi.fetch",
                return_value=self._fetched([snippet]),
            ) as mock_fetch,
        ):
            _fetch_transcript_sync("dQw4w9WgXcQ")

        # English ("en") must be chosen, not Spanish ("es")
        mock_fetch.assert_called_once_with("dQw4w9WgXcQ", languages=["en"])

    def test_falls_back_to_first_when_no_english(self) -> None:
        """Non-English transcript used when no English option exists."""
        from app.core.transcript import _fetch_transcript_sync

        de = self._transcript_entry("German", "de")
        snippet = self._snippet("Hallo")

        with (
            patch("youtube_transcript_api.YouTubeTranscriptApi.list", return_value=[de]),
            patch(
                "youtube_transcript_api.YouTubeTranscriptApi.fetch",
                return_value=self._fetched([snippet], language="German", code="de"),
            ) as mock_fetch,
        ):
            _fetch_transcript_sync("dQw4w9WgXcQ")

        mock_fetch.assert_called_once_with("dQw4w9WgXcQ", languages=["de"])

    def test_metadata_uses_list_not_list_transcripts(self) -> None:
        """`_fetch_metadata_sync` must call `list()`, not the removed `list_transcripts()`."""
        from app.core.transcript import _fetch_metadata_sync

        t1 = self._transcript_entry("English", "en", False)
        t2 = self._transcript_entry("Spanish", "es", True)

        with (
            patch(
                "youtube_transcript_api.YouTubeTranscriptApi.list",
                return_value=[t1, t2],
            ) as mock_list,
        ):
            langs = _fetch_metadata_sync("dQw4w9WgXcQ")

        mock_list.assert_called_once_with("dQw4w9WgXcQ")
        assert len(langs) == 2
        assert langs[0]["language_code"] == "en"
        assert langs[1]["is_generated"] is True

    # ── regression: instance vs class method ──────────────────────────────────

    def test_api_is_instantiated_for_fetch(self) -> None:
        """YouTubeTranscriptApi() must be instantiated; list/fetch must be called on
        the instance — not on the class.

        Regression guard: if someone reverts to YouTubeTranscriptApi.list(video_id)
        (treating it as a class method), this test fails on two assertions:
        - mock_class.assert_called_once_with() fails (class called with video_id, not ())
        - mock_instance.list.assert_called_once_with(video_id) fails (instance never used)
        """
        from app.core.transcript import _fetch_transcript_sync

        snippet = self._snippet("Hello")
        entry = self._transcript_entry()
        fetched = self._fetched([snippet])

        with patch("youtube_transcript_api.YouTubeTranscriptApi") as mock_class:
            mock_instance = mock_class.return_value
            mock_instance.list.return_value = [entry]
            mock_instance.fetch.return_value = fetched

            _fetch_transcript_sync("dQw4w9WgXcQ")

        mock_class.assert_called_once_with()  # constructor called with no args
        mock_instance.list.assert_called_once_with("dQw4w9WgXcQ")
        mock_instance.fetch.assert_called_once_with("dQw4w9WgXcQ", languages=["en"])

    def test_api_is_instantiated_for_metadata(self) -> None:
        """_fetch_metadata_sync must also instantiate YouTubeTranscriptApi."""
        from app.core.transcript import _fetch_metadata_sync

        t1 = self._transcript_entry()

        with patch("youtube_transcript_api.YouTubeTranscriptApi") as mock_class:
            mock_instance = mock_class.return_value
            mock_instance.list.return_value = [t1]

            _fetch_metadata_sync("dQw4w9WgXcQ")

        mock_class.assert_called_once_with()
        mock_instance.list.assert_called_once_with("dQw4w9WgXcQ")


# ── Caching behaviour ──────────────────────────────────────────────────────────


class TestTranscriptCaching:
    """Tests for the in-memory TTL cache wired into TranscriptService."""

    @pytest.fixture
    def cached_settings(self) -> MagicMock:
        """Settings with caching enabled (TTL=60s)."""
        s = MagicMock()
        s.max_transcript_chars = 50_000
        s.transcript_cache_ttl_seconds = 60
        return s

    @pytest.fixture
    def cached_service(self, cached_settings: MagicMock) -> TranscriptService:
        return TranscriptService(cached_settings)

    async def test_second_call_hits_cache_not_network(
        self, cached_service: TranscriptService
    ) -> None:
        """Second fetch for the same video_id must return cached result without calling
        _fetch_transcript_sync again."""
        entries = [{"text": "Hello", "start": 0.0, "duration": 2.0}]
        fetch_result = (entries, "English", "en", False)

        with patch(
            "app.core.transcript._fetch_transcript_sync", return_value=fetch_result
        ) as mock_fetch:
            first = await cached_service.get_transcript("dQw4w9WgXcQ")
            second = await cached_service.get_transcript("dQw4w9WgXcQ")

        # Network was called only once despite two service calls
        mock_fetch.assert_called_once()
        assert first == second

    async def test_cache_miss_calls_network(self, cached_service: TranscriptService) -> None:
        """A video_id that is not cached must trigger a network fetch."""
        fetch_result = (
            [{"text": "Hi", "start": 0.0, "duration": 1.0}],
            "English",
            "en",
            False,
        )

        with patch(
            "app.core.transcript._fetch_transcript_sync", return_value=fetch_result
        ) as mock_fetch:
            result = await cached_service.get_transcript("newvideoidx")

        mock_fetch.assert_called_once_with("newvideoidx")
        assert result.video_id == "newvideoidx"

    async def test_different_video_ids_fetched_separately(
        self, cached_service: TranscriptService
    ) -> None:
        """Cache keys are per video_id — two different IDs must each trigger a fetch."""
        entries = [{"text": "Hi", "start": 0.0, "duration": 1.0}]

        def _side_effect(vid: str) -> tuple:
            return entries, "English", "en", False

        with patch(
            "app.core.transcript._fetch_transcript_sync", side_effect=_side_effect
        ) as mock_fetch:
            await cached_service.get_transcript("aaaaaaaaaaa")
            await cached_service.get_transcript("bbbbbbbbbbb")

        assert mock_fetch.call_count == 2

    async def test_cache_disabled_with_ttl_zero(self, settings: MagicMock) -> None:
        """TTL=0 must disable caching: every call hits the network."""
        service = TranscriptService(settings)  # settings fixture has TTL=0
        entries = [{"text": "Hi", "start": 0.0, "duration": 1.0}]
        fetch_result = (entries, "English", "en", False)

        with patch(
            "app.core.transcript._fetch_transcript_sync", return_value=fetch_result
        ) as mock_fetch:
            await service.get_transcript("dQw4w9WgXcQ")
            await service.get_transcript("dQw4w9WgXcQ")

        assert mock_fetch.call_count == 2

    async def test_get_cache_stats_returns_hit_miss_counts(
        self, cached_service: TranscriptService
    ) -> None:
        """Cache stats must reflect actual hit/miss counts."""
        fetch_result = (
            [{"text": "Test", "start": 0.0, "duration": 2.0}],
            "English",
            "en",
            False,
        )

        with patch(
            "app.core.transcript._fetch_transcript_sync", return_value=fetch_result
        ):
            await cached_service.get_transcript("dQw4w9WgXcQ")  # miss
            await cached_service.get_transcript("dQw4w9WgXcQ")  # hit

        stats = cached_service.get_cache_stats()
        assert isinstance(stats, TranscriptCacheStatsResponse)
        assert stats.result_cache.misses == 1
        assert stats.result_cache.hits == 1
        assert stats.result_cache.hit_rate == 0.5
        assert stats.result_cache.entries == 1
        assert stats.result_cache.ttl_seconds == 60

    async def test_metadata_cache_hit(self, cached_service: TranscriptService) -> None:
        """get_transcript_metadata() must also serve from cache on second call."""
        lang_dicts = [{"language": "English", "language_code": "en", "is_generated": False}]

        with patch(
            "app.core.transcript._fetch_metadata_sync", return_value=lang_dicts
        ) as mock_fetch:
            await cached_service.get_transcript_metadata("dQw4w9WgXcQ")
            await cached_service.get_transcript_metadata("dQw4w9WgXcQ")

        mock_fetch.assert_called_once()

    async def test_get_cache_stats_zero_when_unused(
        self, cached_service: TranscriptService
    ) -> None:
        """Stats must show all zeros before any requests are made."""
        stats = cached_service.get_cache_stats()
        assert stats.result_cache.hits == 0
        assert stats.result_cache.misses == 0
        assert stats.result_cache.entries == 0
        assert stats.metadata_cache.hits == 0
