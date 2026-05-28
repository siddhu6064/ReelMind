"""
UserDocument — one per authenticated user.
Created automatically on first login via Clerk webhook (or lazily on first request).
"""
from datetime import datetime, timezone
from typing import Annotated, Literal

from beanie import Document, Indexed
from pydantic import BaseModel, Field


# ── Sub-models ────────────────────────────────────────────────────────────────

class UserPreferences(BaseModel):
    """User-configurable app preferences."""
    email_notifications: bool = True
    push_notifications: bool = True
    default_note_view: Literal["grid", "list"] = "grid"
    auto_tag: bool = True
    language: str = "en"


class NotionConnection(BaseModel):
    """Stores OAuth tokens for the user's connected Notion workspace."""
    access_token: str = ""
    workspace_id: str = ""
    workspace_name: str = ""
    bot_id: str = ""
    connected_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


# ── Main document ─────────────────────────────────────────────────────────────

class UserDocument(Document):
    """
    ReelMind user record.
    Synced from Clerk on user.created webhook; updated on subscription changes.

    Indexes:
      - clerk_id (unique) — primary lookup key
      - email (unique) — login lookup
    """

    # ── Identity (from Clerk) ─────────────────────────────────────────────────
    clerk_id: Annotated[str, Indexed(unique=True)]
    email: Annotated[str, Indexed(unique=True)] = ""
    first_name: str = ""
    last_name: str = ""
    avatar_url: str | None = None

    # ── Subscription / tier ───────────────────────────────────────────────────
    tier: Literal["free", "pro"] = "free"
    stripe_customer_id: str | None = None
    stripe_subscription_id: str | None = None
    subscription_started_at: datetime | None = None
    subscription_ends_at: datetime | None = None

    # ── Usage counters (reset monthly) ───────────────────────────────────────
    notes_this_month: int = Field(default=0, ge=0)
    usage_reset_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    # ── Notion integration ────────────────────────────────────────────────────
    notion: NotionConnection | None = None

    # ── Push notifications (Expo) ─────────────────────────────────────────────
    expo_push_tokens: list[str] = Field(
        default_factory=list,
        description="One token per device — deduplicated on insert",
    )

    # ── Preferences ───────────────────────────────────────────────────────────
    preferences: UserPreferences = Field(default_factory=UserPreferences)

    # ── Timestamps ────────────────────────────────────────────────────────────
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    class Settings:
        name = "users"
        indexes = [
            [("clerk_id", 1)],
            [("email", 1)],
            [("stripe_customer_id", 1)],
        ]

    # ── Computed helpers ──────────────────────────────────────────────────────

    def is_pro(self) -> bool:
        return self.tier == "pro"

    def can_create_note(self, free_limit: int) -> bool:
        """Check whether user is within their monthly note allowance."""
        if self.is_pro():
            return True
        return self.notes_this_month < free_limit

    def can_create_collection(self, free_limit: int) -> bool:
        """Pro users have unlimited collections."""
        return self.is_pro()  # collection count checked separately at router level

    async def increment_note_count(self) -> None:
        self.notes_this_month += 1
        self.updated_at = datetime.now(timezone.utc)
        await self.save()

    async def reset_monthly_usage(self) -> None:
        now = datetime.now(timezone.utc)
        self.notes_this_month = 0
        self.usage_reset_at = now
        self.updated_at = now
        await self.save()

    async def add_push_token(self, token: str) -> None:
        if token not in self.expo_push_tokens:
            self.expo_push_tokens.append(token)
            self.updated_at = datetime.now(timezone.utc)
            await self.save()

    async def upgrade_to_pro(
        self,
        stripe_customer_id: str,
        stripe_subscription_id: str,
        ends_at: datetime | None = None,
    ) -> None:
        now = datetime.now(timezone.utc)
        self.tier = "pro"
        self.stripe_customer_id = stripe_customer_id
        self.stripe_subscription_id = stripe_subscription_id
        self.subscription_started_at = now
        self.subscription_ends_at = ends_at
        self.updated_at = now
        await self.save()

    async def downgrade_to_free(self) -> None:
        self.tier = "free"
        self.stripe_subscription_id = None
        self.subscription_ends_at = None
        self.updated_at = datetime.now(timezone.utc)
        await self.save()
