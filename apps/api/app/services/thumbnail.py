"""
Thumbnail service.
Downloads the video thumbnail from the platform and uploads it to Cloudflare R2.
Returns the public CDN URL stored on NoteDocument.thumbnail_url.
"""
from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path

import aioboto3
import httpx
import structlog

from app.config import settings

logger = structlog.get_logger(__name__)

SUPPORTED_EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}
DEFAULT_EXTENSION = ".jpg"


class ThumbnailService:

    def __init__(self) -> None:
        self._session = aioboto3.Session(
            aws_access_key_id=settings.cloudflare_r2_access_key_id,
            aws_secret_access_key=settings.cloudflare_r2_secret_access_key,
            region_name="auto",
        )

    async def upload_from_url(self, remote_url: str, note_id: str) -> str:
        """
        Download thumbnail from remote_url and upload to R2.
        Returns the public CDN URL, or empty string on failure.
        """
        if not remote_url:
            return ""

        try:
            return await self._download_and_upload(remote_url, note_id)
        except Exception as e:
            logger.error("thumbnail_upload_failed", note_id=note_id, error=str(e))
            return ""

    async def _download_and_upload(self, remote_url: str, note_id: str) -> str:
        # ── Download ──────────────────────────────────────────────────────────
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            response = await client.get(remote_url)
            response.raise_for_status()
            image_bytes = response.content
            content_type = response.headers.get("content-type", "image/jpeg").split(";")[0]

        extension = SUPPORTED_EXTENSIONS.get(content_type, DEFAULT_EXTENSION)
        r2_key = f"thumbnails/{note_id}{extension}"

        logger.info(
            "thumbnail_uploading",
            note_id=note_id,
            size_kb=round(len(image_bytes) / 1024, 1),
            key=r2_key,
        )

        # ── Upload to R2 ──────────────────────────────────────────────────────
        async with self._session.client(
            "s3",
            endpoint_url=settings.r2_endpoint_url,
        ) as s3:
            await s3.put_object(
                Bucket=settings.cloudflare_r2_bucket_name,
                Key=r2_key,
                Body=image_bytes,
                ContentType=content_type,
                CacheControl="public, max-age=31536000",  # 1 year CDN cache
            )

        public_url = f"{settings.cloudflare_r2_public_url}/{r2_key}"
        logger.info("thumbnail_uploaded", note_id=note_id, url=public_url)
        return public_url

    async def delete(self, note_id: str) -> None:
        """Delete all thumbnails for a note (called on note deletion)."""
        for ext in SUPPORTED_EXTENSIONS.values():
            r2_key = f"thumbnails/{note_id}{ext}"
            try:
                async with self._session.client(
                    "s3", endpoint_url=settings.r2_endpoint_url
                ) as s3:
                    await s3.delete_object(
                        Bucket=settings.cloudflare_r2_bucket_name,
                        Key=r2_key,
                    )
            except Exception:
                pass  # Object may not exist for all extensions


# Module-level singleton
_service: ThumbnailService | None = None


def get_thumbnail_service() -> ThumbnailService:
    global _service
    if _service is None:
        _service = ThumbnailService()
    return _service
