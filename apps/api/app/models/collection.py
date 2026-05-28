"""
CollectionDocument — named groups of NoteDocuments.
Supports both manual collections and smart collections (auto-tagged rules).
"""
from datetime import datetime, timezone
from typing import Annotated

from beanie import Document, Indexed
from pydantic import BaseModel, Field


# ── Smart collection rules ────────────────────────────────────────────────────

class SmartRules(BaseModel):
    """
    Rules that auto-populate a smart collection.
    Currently supports tag matching; will expand post-v1.
    """
    tags: list[str] = Field(
        default_factory=list,
        description="Notes with ANY of these tags are included",
    )
    platforms: list[str] = Field(
        default_factory=list,
        description="Filter by platform (youtube, tiktok, etc.)",
    )
    # Future: min_date, max_date, search_query


# ── Main document ─────────────────────────────────────────────────────────────

class CollectionDocument(Document):
    """
    A named collection of notes, owned by a single user.

    Two modes:
      - Manual: user explicitly drags notes into the collection
      - Smart: auto-populated based on SmartRules (tags, platform filters)

    Indexes:
      - owner_id + created_at (compound) — user's collection list
      - note_ids — efficient membership queries
    """

    # ── Identity ──────────────────────────────────────────────────────────────
    owner_id: Annotated[str, Indexed()]  # Clerk user ID
    name: str = Field(..., min_length=1, max_length=100)
    description: str = Field(default="", max_length=500)

    # ── Contents ──────────────────────────────────────────────────────────────
    note_ids: list[str] = Field(
        default_factory=list,
        description="Ordered list of NoteDocument IDs in this collection",
    )

    # ── Display ───────────────────────────────────────────────────────────────
    cover_image_url: str | None = Field(
        default=None,
        description="R2 CDN URL — defaults to thumbnail of first note",
    )
    emoji: str | None = Field(
        default=None,
        max_length=2,
        description="Optional emoji displayed next to collection name",
    )

    # ── Smart collection ──────────────────────────────────────────────────────
    is_smart_collection: bool = False
    smart_rules: SmartRules = Field(default_factory=SmartRules)

    # ── Timestamps ────────────────────────────────────────────────────────────
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    class Settings:
        name = "collections"
        indexes = [
            [("owner_id", 1), ("created_at", -1)],
            [("owner_id", 1), ("name", 1)],
            "note_ids",
        ]

    def note_count(self) -> int:
        return len(self.note_ids)

    def contains_note(self, note_id: str) -> bool:
        return note_id in self.note_ids

    async def add_note(self, note_id: str) -> None:
        """Add a note to this collection (idempotent)."""
        if note_id not in self.note_ids:
            self.note_ids.append(note_id)
            self.updated_at = datetime.now(timezone.utc)
            await self.save()

    async def remove_note(self, note_id: str) -> None:
        """Remove a note from this collection."""
        if note_id in self.note_ids:
            self.note_ids.remove(note_id)
            self.updated_at = datetime.now(timezone.utc)
            await self.save()
