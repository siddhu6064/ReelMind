"""
Symmetric encryption for sensitive user data (Notion OAuth tokens).
Uses Fernet (AES-128-CBC + HMAC-SHA256) from the cryptography package.

The encryption key is derived from CLERK_SECRET_KEY using PBKDF2,
so rotating the Clerk key effectively invalidates all stored tokens.

Usage:
    from app.utils.crypto import encrypt_token, decrypt_token

    encrypted = encrypt_token("notion_access_token_abc123")
    original  = decrypt_token(encrypted)
"""
from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.config import settings

# Derive a 32-byte Fernet key from the Clerk secret key
# PBKDF2 with 100k iterations — computed once at startup
def _derive_key() -> bytes:
    key_material = settings.clerk_secret_key.encode()
    # Use a fixed salt derived from the app name (not secret, just ensures domain separation)
    salt = b"reelmind_notion_token_v1"
    raw = hashlib.pbkdf2_hmac("sha256", key_material, salt, iterations=100_000, dklen=32)
    return base64.urlsafe_b64encode(raw)


_fernet: Fernet | None = None


def _get_fernet() -> Fernet:
    global _fernet
    if _fernet is None:
        _fernet = Fernet(_derive_key())
    return _fernet


def encrypt_token(plaintext: str) -> str:
    """Encrypt a token string. Returns a URL-safe base64 ciphertext string."""
    if not plaintext:
        return ""
    try:
        return _get_fernet().encrypt(plaintext.encode()).decode()
    except Exception:
        return ""


def decrypt_token(ciphertext: str) -> str:
    """Decrypt a token string. Returns empty string if decryption fails."""
    if not ciphertext:
        return ""
    try:
        return _get_fernet().decrypt(ciphertext.encode()).decode()
    except InvalidToken:
        return ""
    except Exception:
        return ""
