"""
URL security utilities — SSRF (Server-Side Request Forgery) prevention.

Validates that user-submitted video URLs:
1. Use https:// scheme only
2. Point to known supported video platforms
3. Do NOT resolve to private/internal IP ranges
4. Do NOT target internal Railway service hostnames

This prevents an attacker from submitting URLs like:
  http://internal.railway.app/secrets
  http://169.254.169.254/latest/meta-data/  (AWS IMDS)
  http://10.0.0.1/admin
"""
from __future__ import annotations

import ipaddress
import re
import socket
from urllib.parse import urlparse

from app.exceptions import InvalidURLError

# ── Allowed platforms (allowlist beats blocklist) ─────────────────────────────

_ALLOWED_HOSTS = re.compile(
    r"""(
        (www\.)?youtube\.com |
        youtu\.be |
        (www\.)?instagram\.com |
        (www\.)?tiktok\.com |
        (www\.)?twitter\.com |
        (www\.)?x\.com |
        (www\.)?facebook\.com |
        fb\.watch
    )$""",
    re.VERBOSE | re.IGNORECASE,
)

# ── Private / reserved IP ranges ─────────────────────────────────────────────

_PRIVATE_RANGES = [
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),  # link-local / IMDS
    ipaddress.ip_network("::1/128"),           # IPv6 loopback
    ipaddress.ip_network("fc00::/7"),          # IPv6 unique local
]


def _is_private_ip(host: str) -> bool:
    try:
        ip = ipaddress.ip_address(socket.gethostbyname(host))
        return any(ip in net for net in _PRIVATE_RANGES)
    except (socket.gaierror, ValueError):
        return False


def validate_video_url(url: str) -> str:
    """
    Validate and normalise a user-submitted video URL.
    Returns the cleaned URL or raises InvalidURLError.
    """
    url = url.strip()

    # Must start with https://
    if not url.startswith("https://"):
        raise InvalidURLError(url)

    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower()

    if not hostname:
        raise InvalidURLError(url)

    # Must be on an allowed video platform
    if not _ALLOWED_HOSTS.match(hostname):
        raise InvalidURLError(url)

    # Must not resolve to a private/internal IP
    if _is_private_ip(hostname):
        raise InvalidURLError(url)

    # Strip any auth credentials embedded in the URL (user:pass@host)
    if parsed.username or parsed.password:
        raise InvalidURLError(url)

    return url
