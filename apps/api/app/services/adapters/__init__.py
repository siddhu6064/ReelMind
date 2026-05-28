"""
Adapter registry — import get_adapter() to get the right adapter for any URL.
"""
from app.models.note import Platform
from app.services.adapters.base import PlatformAdapter, VideoMetadata, detect_platform, is_supported_url
from app.services.adapters.facebook import FacebookAdapter
from app.services.adapters.instagram import InstagramAdapter
from app.services.adapters.tiktok import TikTokAdapter
from app.services.adapters.twitter import TwitterAdapter
from app.services.adapters.youtube import YouTubeAdapter

_ADAPTERS: list[PlatformAdapter] = [
    YouTubeAdapter(),
    InstagramAdapter(),
    TikTokAdapter(),
    TwitterAdapter(),
    FacebookAdapter(),
]


def get_adapter(url: str) -> PlatformAdapter:
    """Return the correct adapter for the given URL."""
    for adapter in _ADAPTERS:
        if adapter.can_handle(url):
            return adapter
    raise ValueError(f"No adapter found for URL: {url}")


__all__ = [
    "get_adapter",
    "detect_platform",
    "is_supported_url",
    "PlatformAdapter",
    "VideoMetadata",
    "YouTubeAdapter",
    "InstagramAdapter",
    "TikTokAdapter",
    "TwitterAdapter",
    "FacebookAdapter",
]
