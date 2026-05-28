"""
JobDocument — tracks async note-processing jobs.
One JobDocument per NoteDocument; lifecycle managed by ARQ worker.

Status FSM:
  queued → running → done
                  → failed (retried up to max_retries times)
"""
from datetime import datetime, timezone
from typing import Annotated, Literal

from beanie import Document, Indexed
from pydantic import Field


JobStatus = Literal["queued", "running", "done", "failed"]

PROCESSING_STAGES = [
    "queued",
    "fetching_metadata",
    "transcribing",
    "generating_notes",
    "embedding",
    "done",
]


class JobDocument(Document):
    """
    Async job record for note processing.

    Indexes:
      - owner_id + status — user's pending jobs
      - note_id (unique) — fast lookup from note
      - queued_at — TTL-based cleanup (configured in Atlas)
    """

    # ── Relationships ─────────────────────────────────────────────────────────
    note_id: Annotated[str, Indexed(unique=True)]
    owner_id: Annotated[str, Indexed()]

    # ── Status FSM ────────────────────────────────────────────────────────────
    status: JobStatus = "queued"
    current_stage: str = "queued"

    # ── Retry tracking ────────────────────────────────────────────────────────
    retry_count: int = Field(default=0, ge=0)
    max_retries: int = Field(default=3, ge=0)
    error_log: list[str] = Field(
        default_factory=list,
        description="Error messages from each failed attempt",
    )

    # ── Timing ────────────────────────────────────────────────────────────────
    queued_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    started_at: datetime | None = None
    completed_at: datetime | None = None

    class Settings:
        name = "jobs"
        indexes = [
            [("owner_id", 1), ("status", 1)],
            [("owner_id", 1), ("queued_at", -1)],
            # TTL index: purge completed jobs after 7 days
            # Create this in Atlas UI:
            #   Field: completed_at, expireAfterSeconds: 604800
        ]

    # ── State transitions ─────────────────────────────────────────────────────

    async def mark_running(self) -> None:
        self.status = "running"
        self.current_stage = "fetching_metadata"
        self.started_at = datetime.now(timezone.utc)
        await self.save()

    async def update_stage(self, stage: str) -> None:
        """Broadcast progress — called by worker between steps."""
        self.current_stage = stage
        await self.save()

    async def mark_done(self) -> None:
        now = datetime.now(timezone.utc)
        self.status = "done"
        self.current_stage = "done"
        self.completed_at = now
        await self.save()

    async def mark_failed(self, error: str) -> None:
        now = datetime.now(timezone.utc)
        self.status = "failed"
        self.error_log.append(f"[{now.isoformat()}] {error}")
        self.completed_at = now
        await self.save()

    async def mark_retry(self, error: str) -> None:
        """Record a failure but keep status as queued for re-processing."""
        self.retry_count += 1
        self.error_log.append(f"[attempt {self.retry_count}] {error}")
        self.status = "queued"
        self.current_stage = "queued"
        await self.save()

    def can_retry(self) -> bool:
        return self.retry_count < self.max_retries

    def duration_seconds(self) -> float | None:
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None
