"""
Platform adapter base class and URL router.
Each platform implements PlatformAdapter and returns a VideoMetadata object.
"""
from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum

from app.models.note import Platform


# ── Video metadata returned by every adapter ──────────────────────────────────

@dataclass
class VideoMetadata:
    """Normalized metadata returned by any platform adapter."""
    platform: Platform
    source_url: str
    title: str
    description: str = ""
    channel_name: str = ""
    channel_url: str = ""
    duration_seconds: int = 0
    view_count: int | None = None
    like_count: int | None = None
    upload_date: str = ""                    # YYYYMMDD
    language: str = "en"
    thumbnail_url: str = ""                  # remote URL (before R2 upload)

    # Transcript sources (in preference order)
    official_transcript: str = ""            # from YouTube captions / platform API
    audio_file_path: str = ""               # local tmp path for Whisper fallback
    caption_source: str = "none"            # "official_captions" | "whisper" | "none"

    # Raw yt-dlp info dict for debugging
    raw_info: dict = field(default_factory=dict)


# ── URL routing ───────────────────────────────────────────────────────────────

_PLATFORM_PATTERNS: list[tuple[re.Pattern, Platform]] = [
    (re.compile(r"(youtube\.com|youtu\.be)", re.I), Platform.youtube),
    (re.compile(r"instagram\.com", re.I),            Platform.instagram),
    (re.compile(r"tiktok\.com", re.I),               Platform.tiktok),
    (re.compile(r"(twitter\.com|x\.com)", re.I),     Platform.twitter),
    (re.compile(r"facebook\.com|fb\.watch", re.I),   Platform.facebook),
]


def detect_platform(url: str) -> Platform:
    """Return the Platform enum for a given URL, or Platform.unknown."""
    for pattern, platform in _PLATFORM_PATTERNS:
        if pattern.search(url):
            return platform
    return Platform.unknown


def is_supported_url(url: str) -> bool:
    return detect_platform(url) != Platform.unknown


# ── Abstract base ─────────────────────────────────────────────────────────────

class PlatformAdapter(ABC):
    """
    Abstract base class for all platform adapters.

    Subclasses implement fetch_metadata() which:
      1. Validates / normalizes the URL
      2. Fetches title, description, duration, thumbnail
      3. Tries to get an official transcript (YouTube captions, etc.)
      4. Falls back to downloading audio for Whisper transcription
      5. Returns VideoMetadata
    """

    @property
    @abstractmethod
    def platform(self) -> Platform:
        ...

    @abstractmethod
    async def fetch_metadata(self, url: str) -> VideoMetadata:
        """Fetch all video metadata. May download audio as side effect."""
        ...

    @abstractmethod
    def can_handle(self, url: str) -> bool:
        """Return True if this adapter handles the given URL."""
        ...
