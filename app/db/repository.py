"""
SQLite persistence layer for generated learning packages.

Uses aiosqlite so all I/O is non-blocking and compatible with the FastAPI
event loop.  A new connection is opened per operation — safe for async use
since each coroutine gets its own connection.

The singleton pattern (get_repository) ensures a single in-process metrics
counter persists across requests.  Table creation is idempotent and runs once
at application startup via ensure_table().
"""

import os
import pathlib
from dataclasses import dataclass
from datetime import datetime, timezone

import aiosqlite
import structlog

from app.config import Settings
from app.db.models import StoredLearningRecord
from app.exceptions import ConfigurationError
from app.models.responses import ContentAnalysisResult, LearningPackage

log = structlog.get_logger(__name__)

_CREATE_TABLE_SQL = """
    CREATE TABLE IF NOT EXISTS learning_packages (
        video_id        TEXT PRIMARY KEY,
        title           TEXT NOT NULL,
        transcript_hash TEXT NOT NULL,
        analysis_json   TEXT NOT NULL,
        package_json    TEXT NOT NULL,
        created_at      TEXT NOT NULL
    )
"""

_SELECT_SQL = (
    "SELECT video_id, title, transcript_hash, analysis_json, package_json, created_at "
    "FROM learning_packages WHERE video_id = ?"
)

_UPSERT_SQL = """
    INSERT OR REPLACE INTO learning_packages
        (video_id, title, transcript_hash, analysis_json, package_json, created_at)
    VALUES (?, ?, ?, ?, ?, ?)
"""


@dataclass
class RepositoryMetrics:
    hits: int
    misses: int
    saves: int
    hit_rate: float


class LearningPackageRepository:
    """Async repository for persisting and retrieving LearningPackage records."""

    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        self._hits = 0
        self._misses = 0
        self._saves = 0

    @property
    def db_path(self) -> str:
        """The current (possibly resolved) database file path."""
        return self._db_path

    # ── Schema ─────────────────────────────────────────────────────────────────

    async def ensure_table(self) -> None:
        """Resolve the database path, create parent directories, verify write
        access, and create the table if it does not exist.

        Raises ConfigurationError immediately with an actionable message if
        the directory cannot be created or is not writable — rather than
        letting SQLite surface an opaque OperationalError later.
        """
        db_path = pathlib.Path(self._db_path).resolve()

        # Create parent directory (no-op if it already exists)
        try:
            db_path.parent.mkdir(parents=True, exist_ok=True)
        except PermissionError as exc:
            raise ConfigurationError(
                f"Cannot create database directory '{db_path.parent}'. "
                f"Set DATABASE_PATH to a writable location "
                f"(e.g. DATABASE_PATH=/tmp/learning_packages.db).",
                code="CONFIGURATION_ERROR",
                detail=str(exc),
            ) from exc

        # Verify the directory is actually writable before handing to SQLite
        writable = os.access(str(db_path.parent), os.W_OK)
        log.info("db_path_resolved", path=str(db_path), parent_writable=writable)

        if not writable:
            raise ConfigurationError(
                f"Database directory '{db_path.parent}' is not writable by the "
                f"current user. Set DATABASE_PATH to a writable location "
                f"(e.g. DATABASE_PATH=/tmp/learning_packages.db).",
                code="CONFIGURATION_ERROR",
            )

        # Normalise to the resolved absolute path for all subsequent connections
        self._db_path = str(db_path)

        async with aiosqlite.connect(self._db_path) as db:
            await db.execute(_CREATE_TABLE_SQL)
            await db.commit()

    # ── CRUD ───────────────────────────────────────────────────────────────────

    async def get(self, video_id: str) -> StoredLearningRecord | None:
        """Return the stored record for video_id, or None if not found."""
        async with aiosqlite.connect(self._db_path) as db:
            async with db.execute(_SELECT_SQL, (video_id,)) as cursor:
                row = await cursor.fetchone()

        if row is None:
            self._misses += 1
            log.info("db_miss", video_id=video_id)
            return None

        self._hits += 1
        log.info("db_hit", video_id=video_id)
        return self._row_to_record(row)

    async def save(self, record: StoredLearningRecord) -> None:
        """Persist record; replaces any existing entry for the same video_id."""
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute(
                _UPSERT_SQL,
                (
                    record.video_id,
                    record.title,
                    record.transcript_hash,
                    record.analysis_result.model_dump_json(),
                    record.learning_package.model_dump_json(),
                    record.created_at.isoformat(),
                ),
            )
            await db.commit()

        self._saves += 1
        log.info("db_save", video_id=record.video_id, title=record.title)

    # ── Metrics ────────────────────────────────────────────────────────────────

    @property
    def metrics(self) -> RepositoryMetrics:
        total = self._hits + self._misses
        return RepositoryMetrics(
            hits=self._hits,
            misses=self._misses,
            saves=self._saves,
            hit_rate=round(self._hits / total, 3) if total > 0 else 0.0,
        )

    # ── Internal ───────────────────────────────────────────────────────────────

    @staticmethod
    def _row_to_record(row: tuple) -> StoredLearningRecord:  # type: ignore[type-arg]
        video_id, title, transcript_hash, analysis_json, package_json, created_at_str = row
        return StoredLearningRecord(
            video_id=video_id,
            title=title,
            transcript_hash=transcript_hash,
            analysis_result=ContentAnalysisResult.model_validate_json(analysis_json),
            learning_package=LearningPackage.model_validate_json(package_json),
            created_at=datetime.fromisoformat(created_at_str),
        )


# ── Singleton factory ──────────────────────────────────────────────────────────

_repository_instance: LearningPackageRepository | None = None


def get_repository(settings: Settings) -> LearningPackageRepository:
    """Return the process-level singleton repository.

    Created on first call.  Ensures the in-process metrics counters persist
    across requests.  Tests reset this via the _reset_repository fixture.
    """
    global _repository_instance
    if _repository_instance is None:
        _repository_instance = LearningPackageRepository(settings.database_path)
    return _repository_instance
