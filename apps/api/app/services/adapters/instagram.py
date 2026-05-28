"""
Instagram Reels adapter.
Instagram does not provide official captions via yt-dlp,
so we always fall back to Whisper.
"""
from __future__ import annotations

import os
import re
import tempfile
from typing import Any

import structlog
import yt_dlp

from app.models.note import Platform
from app.services.adapters.base import PlatformAdapter, VideoMetadata
from app.services.adapters.youtube import _YTDLP_BASE_OPTS

logger = structlog.get_logger(__name__)


class InstagramAdapter(PlatformAdapter):

    @property
    def platform(self) -> Platform:
        return Platform.instagram

    def can_handle(self, url: str) -> bool:
        return bool(re.search(r"instagram\.com", url, re.I))

    async def fetch_metadata(self, url: str) -> VideoMetadata:
        logger.info("instagram_fetch_start", url=url)

        tmp_dir = tempfile.mkdtemp(prefix="reelmind_ig_")
        output_template = os.path.join(tmp_dir, "%(id)s.%(ext)s")

        opts = {
            **_YTDLP_BASE_OPTS,
            "format": "bestaudio[ext=m4a]/bestaudio/best",
            "outtmpl": output_template,
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "128",
            }],
        }

        with yt_dlp.YoutubeDL(opts) as ydl:
            info: dict[str, Any] = ydl.extract_info(url, download=True) or {}

        audio_files = [f for f in os.listdir(tmp_dir) if f.endswith(".mp3")]
        audio_path = os.path.join(tmp_dir, audio_files[0]) if audio_files else ""

        duration = int(info.get("duration") or 0)

        return VideoMetadata(
            platform=Platform.instagram,
            source_url=url,
            title=info.get("title") or info.get("description") or "Instagram Reel",
            description=(info.get("description") or "")[:2000],
            channel_name=info.get("uploader") or info.get("channel") or "",
            duration_seconds=duration,
            view_count=info.get("view_count"),
            like_count=info.get("like_count"),
            thumbnail_url=info.get("thumbnail") or "",
            audio_file_path=audio_path,
            caption_source="whisper",
            raw_info={k: v for k, v in info.items() if k in (
                "id", "title", "uploader", "duration", "view_count",
            )},
        )
