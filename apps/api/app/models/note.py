"""
NoteDocument — the core data model for ReelMind.
Every video a user imports becomes a NoteDocument.
"""
from datetime import datetime, timezone
from enum import Enum
from typing import Annotated

from beanie import Document, Indexed
from pydantic import BaseModel, Field, HttpUrl


# ── Enums ─────────────────────────────────────────────────────────────────────

class Platform(str, Enum):
    youtube = "youtube"
    instagram = "instagram"
    tiktok = "tiktok"
    twitter = "twitter"
    facebook = "facebook"
    unknown = "unknown"


class NoteStatus(str, Enum):
    pending = "pending"
    processing = "processing"
    complete = "complete"
    failed = "failed"


# ── Sub-models ────────────────────────────────────────────────────────────────

class KeyPoint(BaseModel):
    """A key insight from the video, grounded to a specific timestamp."""
    text: str = Field(..., min_length=1, max_length=500)
    timestamp: str = Field(
        ...,
        description="MM:SS or HH:MM:SS format",
        pattern=r"^\d{1,2}:\d{2}(:\d{2})?$",
    )
    timestamp_seconds: int = Field(default=0, ge=0)


class Quote(BaseModel):
    """A notable verbatim quote from the video."""
    text: str = Field(..., min_length=1, max_length=1000)
    speaker: str | None = Field(default=None, max_length=200)
    timestamp: str | None = Field(
        default=None,
        pattern=r"^\d{1,2}:\d{2}(:\d{2})?$",
    )
    timestamp_seconds: int | None = Field(default=None, ge=0)


class ActionItem(BaseModel):
    """A concrete, first-person action item extracted from the video."""
    text: str = Field(
        ...,
        min_length=1,
        max_length=300,
        description="Should begin with a verb: 'Do X', 'Review Y', 'Try Z'",
    )
    completed: bool = False


class RawMetadata(BaseModel):
    """Raw metadata fetched from the platform adapter — preserved for debugging."""
    original_title: str | None = None
    channel_name: str | None = None
    channel_url: str | None = None
    view_count: int | None = None
    like_count: int | None = None
    upload_date: str | None = None
    description: str | None = None
    tags: list[str] = Field(default_factory=list)
    language: str | None = None
    caption_source: str | None = Field(
        default=None,
        description="'official_captions' | 'whisper' | 'none'",
    )


# ── Main document ─────────────────────────────────────────────────────────────

class NoteDocument(Document):
    """
    The primary document for ReelMind. One per imported video.

    Indexes:
      - owner_id + createdAt (compound) — library queries
      - owner_id + tags (compound) — tag filtering
      - embeddings — Atlas Vector Search (configured in Atlas UI, not Beanie)
      - status — job polling
    """

    # ── Identity ──────────────────────────────────────────────────────────────
    owner_id: Annotated[str, Indexed()]  # Clerk user ID
    source_url: str = Field(..., description="Original video URL shared by user")
    platform: Platform = Platform.unknown

    # ── Video metadata ────────────────────────────────────────────────────────
    title: str = Field(default="", max_length=500)
    thumbnail_url: str | None = Field(
        default=None,
        description="Public R2 CDN URL for the video thumbnail",
    )
    duration_seconds: int | None = Field(default=None, ge=0)
    duration_formatted: str | None = Field(
        default=None,
        description="Human-readable: '12:34' or '1:23:45'",
    )

    # ── AI-generated note content ─────────────────────────────────────────────
    tldr: str = Field(
        default="",
        max_length=600,
        description="2–4 sentence summary of the video",
    )
    key_points: list[KeyPoint] = Field(
        default_factory=list,
        description="4–10 key points, each grounded to a timestamp",
    )
    quotes: list[Quote] = Field(
        default_factory=list,
        description="Notable verbatim quotes from the video",
    )
    action_items: list[ActionItem] = Field(
        default_factory=list,
        description="2–5 concrete, first-person actions",
    )
    tags: list[Annotated[str, Field(max_length=50)]] = Field(
        default_factory=list,
        description="3–8 auto-generated tags, editable by user",
    )

    # ── Full transcript ────────────────────────────────────────────────────────
    transcript: str = Field(
        default="",
        description="Full transcript — used for AI chat context",
    )

    # ── Semantic embeddings (Atlas Vector Search) ─────────────────────────────
    embeddings: list[float] = Field(
        default_factory=list,
        description="1536-dim OpenAI text-embedding-3-small vector",
    )

    # ── Raw metadata from platform adapter ───────────────────────────────────
    raw_metadata: RawMetadata = Field(default_factory=RawMetadata)

    # ── User annotations ──────────────────────────────────────────────────────
    user_notes: str = Field(
        default="",
        max_length=10000,
        description="Free-form user annotations (Markdown supported)",
    )

    # ── Processing state ──────────────────────────────────────────────────────
    status: NoteStatus = NoteStatus.pending
    error_message: str | None = None

    # ── Timestamps ────────────────────────────────────────────────────────────
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    processed_at: datetime | None = None

    class Settings:
        name = "notes"
        indexes = [
            [("owner_id", 1), ("created_at", -1)],   # library queries
            [("owner_id", 1), ("tags", 1)],            # tag filtering
            [("owner_id", 1), ("status", 1)],          # job polling
            [("owner_id", 1), ("platform", 1)],        # platform filtering
        ]
        # NOTE: The Atlas Vector Search index on `embeddings` must be
        # created manually in the Atlas UI (not supported by Beanie):
        #
        #   Index name: note_embeddings_index
        #   Field:      embeddings
        #   Dimensions: 1536
        #   Similarity: cosine
        #
        # See: docs/atlas-vector-search-setup.md

    async def mark_processing(self) -> None:
        """Transition note to processing state."""
        self.status = NoteStatus.processing
        self.updated_at = datetime.now(timezone.utc)
        await self.save()

    async def mark_complete(self) -> None:
        """Transition note to complete state after AI processing."""
        now = datetime.now(timezone.utc)
        self.status = NoteStatus.complete
        self.processed_at = now
        self.updated_at = now
        await self.save()

    async def mark_failed(self, error: str) -> None:
        """Transition note to failed state with error message."""
        self.status = NoteStatus.failed
        self.error_message = error
        self.updated_at = datetime.now(timezone.utc)
        await self.save()

    def get_embed_text(self) -> str:
        """
        Concatenate all note text for embedding generation.
        This is the string sent to OpenAI text-embedding-3-small.
        """
        parts = [self.title, self.tldr]
        parts.extend(kp.text for kp in self.key_points)
        parts.extend(q.text for q in self.quotes)
        parts.extend(ai.text for ai in self.action_items)
        parts.extend(self.tags)
        return " ".join(p for p in parts if p)
