"""
YouTube platform adapter.
Preference order for transcripts:
  1. Official YouTube captions via yt-dlp (fast, free, accurate)
  2. Whisper fallback (audio download → transcription service)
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

logger = structlog.get_logger(__name__)

_YT_PATTERNS = [
    re.compile(r"youtube\.com/watch\?.*v=([A-Za-z0-9_-]{11})"),
    re.compile(r"youtu\.be/([A-Za-z0-9_-]{11})"),
    re.compile(r"youtube\.com/shorts/([A-Za-z0-9_-]{11})"),
]

_YTDLP_BASE_OPTS: dict[str, Any] = {
    "quiet": True,
    "no_warnings": True,
    "extract_flat": False,
}


def _extract_video_id(url: str) -> str | None:
    for pattern in _YT_PATTERNS:
        m = pattern.search(url)
        if m:
            return m.group(1)
    return None


def _format_duration(seconds: int) -> str:
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


class YouTubeAdapter(PlatformAdapter):

    @property
    def platform(self) -> Platform:
        return Platform.youtube

    def can_handle(self, url: str) -> bool:
        return bool(_extract_video_id(url))

    async def fetch_metadata(self, url: str) -> VideoMetadata:
        video_id = _extract_video_id(url)
        if not video_id:
            raise ValueError(f"Cannot extract YouTube video ID from: {url}")

        logger.info("youtube_fetch_start", video_id=video_id)

        # ── Step 1: Get info dict (no download yet) ───────────────────────────
        info = await self._get_info(url)

        duration = int(info.get("duration") or 0)
        meta = VideoMetadata(
            platform=Platform.youtube,
            source_url=url,
            title=info.get("title", ""),
            description=(info.get("description") or "")[:2000],
            channel_name=info.get("uploader") or info.get("channel") or "",
            channel_url=info.get("uploader_url") or info.get("channel_url") or "",
            duration_seconds=duration,
            view_count=info.get("view_count"),
            like_count=info.get("like_count"),
            upload_date=info.get("upload_date") or "",
            language=info.get("language") or "en",
            thumbnail_url=self._best_thumbnail(info),
            raw_info={k: v for k, v in info.items() if k in (
                "id", "title", "uploader", "duration", "view_count",
                "upload_date", "categories", "tags",
            )},
        )

        # ── Step 2: Try official captions first ───────────────────────────────
        transcript = await self._try_official_captions(url, info)
        if transcript:
            meta.official_transcript = transcript
            meta.caption_source = "official_captions"
            logger.info("youtube_captions_found", video_id=video_id, chars=len(transcript))
        else:
            # Fall back: download audio for Whisper
            audio_path = await self._download_audio(url, video_id)
            meta.audio_file_path = audio_path
            meta.caption_source = "whisper"
            logger.info("youtube_whisper_fallback", video_id=video_id)

        return meta

    async def _get_info(self, url: str) -> dict[str, Any]:
        opts = {**_YTDLP_BASE_OPTS, "skip_download": True}
        with yt_dlp.YoutubeDL(opts) as ydl:
            return ydl.extract_info(url, download=False) or {}

    async def _try_official_captions(
        self, url: str, info: dict[str, Any]
    ) -> str:
        """
        Extract English captions from the yt-dlp info dict.
        Returns plain text or empty string if none found.
        """
        subtitles: dict = info.get("subtitles") or {}
        auto_captions: dict = info.get("automatic_captions") or {}

        # Prefer manual captions over auto-generated
        for lang_key in ("en", "en-US", "en-GB"):
            for source in (subtitles, auto_captions):
                if lang_key in source:
                    tracks = source[lang_key]
                    # Prefer json3 > vtt > srv1 formats
                    for fmt in ("json3", "vtt", "srv1", "srv2", "srv3"):
                        track = next((t for t in tracks if t.get("ext") == fmt), None)
                        if track and track.get("url"):
                            text = await self._fetch_caption_text(track["url"], fmt)
                            if text:
                                return text

        return ""

    async def _fetch_caption_text(self, caption_url: str, fmt: str) -> str:
        """Download and parse a caption file into plain text."""
        import httpx
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(caption_url)
                resp.raise_for_status()
                raw = resp.text

            if fmt == "json3":
                return self._parse_json3_captions(raw)
            else:
                return self._parse_vtt_captions(raw)
        except Exception as e:
            logger.warning("caption_fetch_failed", fmt=fmt, error=str(e))
            return ""

    def _parse_json3_captions(self, raw: str) -> str:
        import json
        try:
            data = json.loads(raw)
            events = data.get("events", [])
            parts = []
            for event in events:
                for seg in event.get("segs") or []:
                    text = seg.get("utf8", "")
                    if text and text != "\n":
                        parts.append(text.strip())
            return " ".join(p for p in parts if p)
        except Exception:
            return ""

    def _parse_vtt_captions(self, raw: str) -> str:
        lines = raw.splitlines()
        text_lines = []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            if line.startswith("WEBVTT"):
                continue
            if "-->" in line:
                continue
            if line.isdigit():
                continue
            # Strip HTML tags
            clean = re.sub(r"<[^>]+>", "", line)
            if clean:
                text_lines.append(clean)
        return " ".join(text_lines)

    async def _download_audio(self, url: str, video_id: str) -> str:
        """Download audio to a temp file for Whisper transcription."""
        tmp_dir = tempfile.mkdtemp(prefix="reelmind_yt_")
        output_template = os.path.join(tmp_dir, f"{video_id}.%(ext)s")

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
            ydl.download([url])

        mp3_path = os.path.join(tmp_dir, f"{video_id}.mp3")
        if not os.path.exists(mp3_path):
            # Find whatever was downloaded
            files = os.listdir(tmp_dir)
            if files:
                mp3_path = os.path.join(tmp_dir, files[0])

        return mp3_path

    def _best_thumbnail(self, info: dict[str, Any]) -> str:
        thumbnails = info.get("thumbnails") or []
        if thumbnails:
            # yt-dlp orders thumbnails by quality; take the last (best)
            return thumbnails[-1].get("url") or info.get("thumbnail") or ""
        return info.get("thumbnail") or ""
