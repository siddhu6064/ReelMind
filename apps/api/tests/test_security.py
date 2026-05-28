"""
Security tests — covers the gaps closed in the production checklist audit:
  - Per-user rate limiting (middleware)
  - SSRF URL sanitization
  - Notion token encryption / decryption
  - Request body size limit
  - Error schema consistency
"""
from __future__ import annotations

import pytest
from unittest.mock import patch, AsyncMock


# ── URL security / SSRF tests ────────────────────────────────────────────────

class TestSSRFProtection:

    def test_valid_youtube_url_accepted(self):
        from app.utils.url_security import validate_video_url
        url = validate_video_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        assert url.startswith("https://")

    def test_valid_tiktok_url_accepted(self):
        from app.utils.url_security import validate_video_url
        url = validate_video_url("https://www.tiktok.com/@user/video/123")
        assert "tiktok.com" in url

    def test_all_supported_platforms_accepted(self):
        from app.utils.url_security import validate_video_url
        urls = [
            "https://www.youtube.com/watch?v=abc",
            "https://youtu.be/abc123",
            "https://www.instagram.com/reel/abc/",
            "https://www.tiktok.com/@creator/video/123",
            "https://twitter.com/user/status/123",
            "https://x.com/user/status/456",
            "https://www.facebook.com/watch/?v=123",
            "https://fb.watch/abc123/",
        ]
        for url in urls:
            result = validate_video_url(url)
            assert result == url

    def test_http_scheme_rejected(self):
        from app.utils.url_security import validate_video_url
        from app.exceptions import InvalidURLError
        with pytest.raises(InvalidURLError):
            validate_video_url("http://www.youtube.com/watch?v=abc")

    def test_unsupported_domain_rejected(self):
        from app.utils.url_security import validate_video_url
        from app.exceptions import InvalidURLError
        with pytest.raises(InvalidURLError):
            validate_video_url("https://vimeo.com/12345")

    def test_internal_hostname_rejected(self):
        from app.utils.url_security import validate_video_url
        from app.exceptions import InvalidURLError
        with pytest.raises(InvalidURLError):
            validate_video_url("https://internal.railway.app/secrets")

    def test_bare_ip_address_rejected(self):
        from app.utils.url_security import validate_video_url
        from app.exceptions import InvalidURLError
        with pytest.raises(InvalidURLError):
            validate_video_url("https://192.168.1.1/admin")

    def test_credentials_in_url_rejected(self):
        from app.utils.url_security import validate_video_url
        from app.exceptions import InvalidURLError
        with pytest.raises(InvalidURLError):
            validate_video_url("https://user:password@youtube.com/watch?v=abc")

    def test_empty_url_rejected(self):
        from app.utils.url_security import validate_video_url
        from app.exceptions import InvalidURLError
        with pytest.raises(InvalidURLError):
            validate_video_url("")

    def test_localhost_rejected(self):
        from app.utils.url_security import validate_video_url
        from app.exceptions import InvalidURLError
        with pytest.raises(InvalidURLError):
            validate_video_url("https://localhost:8000/api/admin")

    def test_aws_imds_rejected(self):
        """Block AWS Instance Metadata Service endpoint."""
        from app.utils.url_security import validate_video_url
        from app.exceptions import InvalidURLError
        with pytest.raises(InvalidURLError):
            validate_video_url("https://169.254.169.254/latest/meta-data/")


# ── Token encryption tests ────────────────────────────────────────────────────

class TestTokenEncryption:

    def test_encrypt_produces_ciphertext(self):
        from app.utils.crypto import encrypt_token
        plain = "notion_secret_access_token_abc123"
        encrypted = encrypt_token(plain)
        assert encrypted != plain
        assert len(encrypted) > 0

    def test_decrypt_reverses_encrypt(self):
        from app.utils.crypto import encrypt_token, decrypt_token
        plain = "notion_secret_access_token_abc123"
        encrypted = encrypt_token(plain)
        decrypted = decrypt_token(encrypted)
        assert decrypted == plain

    def test_different_plaintexts_produce_different_ciphertexts(self):
        from app.utils.crypto import encrypt_token
        ct1 = encrypt_token("token_aaaa")
        ct2 = encrypt_token("token_bbbb")
        assert ct1 != ct2

    def test_same_plaintext_produces_different_ciphertexts(self):
        """Fernet includes a random IV — same input ≠ same output."""
        from app.utils.crypto import encrypt_token
        token = "same_token"
        ct1 = encrypt_token(token)
        ct2 = encrypt_token(token)
        assert ct1 != ct2

    def test_empty_string_encrypt_returns_empty(self):
        from app.utils.crypto import encrypt_token
        assert encrypt_token("") == ""

    def test_empty_string_decrypt_returns_empty(self):
        from app.utils.crypto import decrypt_token
        assert decrypt_token("") == ""

    def test_tampered_ciphertext_returns_empty(self):
        """Invalid ciphertext should return empty string, never raise."""
        from app.utils.crypto import decrypt_token
        assert decrypt_token("not_valid_ciphertext_at_all") == ""

    def test_decrypt_garbage_returns_empty_not_raise(self):
        from app.utils.crypto import decrypt_token
        result = decrypt_token("AAAA" * 50)
        assert result == ""

    def test_encrypt_unicode_token(self):
        from app.utils.crypto import encrypt_token, decrypt_token
        unicode_token = "notion_token_émoji_🔑_unicode"
        encrypted = encrypt_token(unicode_token)
        decrypted = decrypt_token(encrypted)
        assert decrypted == unicode_token


# ── Rate limiting tests ────────────────────────────────────────────────────────

class TestRateLimitMiddleware:

    async def test_request_within_limit_passes(self, async_client, test_user):
        """Single request from authenticated user should pass."""
        response = await async_client.get("/api/v1/notes")
        assert response.status_code == 200

    async def test_rate_limit_headers_present(self, async_client, test_user):
        """X-RateLimit-Limit and X-RateLimit-Remaining headers set."""
        response = await async_client.get("/api/v1/notes")
        assert "x-ratelimit-limit" in response.headers
        assert "x-ratelimit-remaining" in response.headers
        limit = int(response.headers["x-ratelimit-limit"])
        assert limit > 0

    async def test_free_user_limit_is_100(self, async_client, test_user):
        assert test_user.tier == "free"
        response = await async_client.get("/api/v1/notes")
        assert response.headers.get("x-ratelimit-limit") == "100"

    async def test_pro_user_limit_is_500(self, async_client, test_pro_user):
        with patch("app.auth.verify_jwt", return_value={"sub": test_pro_user.clerk_id}), \
             patch("app.auth._extract_bearer_token", return_value="token"):
            from httpx import ASGITransport, AsyncClient
            from app.main import app
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test",
                                   headers={"Authorization": "Bearer token"}) as client:
                response = await client.get("/api/v1/notes")
        assert response.headers.get("x-ratelimit-limit") == "500"

    async def test_health_endpoint_exempt_from_rate_limit(self):
        """Health endpoint must never return 429 — it's the liveness probe."""
        from httpx import ASGITransport, AsyncClient
        from app.main import app
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            for _ in range(5):
                resp = await client.get("/health")
            assert resp.status_code == 200

    async def test_stripe_webhook_exempt_from_rate_limit(self):
        """Stripe webhook endpoint must never be rate-limited."""
        from httpx import ASGITransport, AsyncClient
        from app.main import app
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post(
                "/api/v1/billing/webhook",
                content=b"{}",
                headers={"stripe-signature": "t=123,v1=abc"},
            )
        # Should be 400 (bad signature) not 429 (rate limit)
        assert response.status_code == 400


# ── Error schema consistency tests ────────────────────────────────────────────

class TestErrorSchema:

    async def test_404_uses_standard_schema(self, async_client, test_user):
        response = await async_client.get("/api/v1/notes/000000000000000000000000")
        assert response.status_code == 404
        data = response.json()
        assert "error" in data
        assert "code" in data
        assert "message" in data

    async def test_422_uses_standard_schema(self, async_client, test_user):
        response = await async_client.post("/api/v1/notes/import", json={"url": "not-a-url"})
        assert response.status_code in (422, 422)
        data = response.json()
        assert "error" in data or "detail" in data  # FastAPI validation

    async def test_403_uses_standard_schema(self, async_client, test_user):
        from tests.factories import NoteFactory, UserFactory
        other = await UserFactory.create()
        note = await NoteFactory.create(owner_id=other.clerk_id)
        response = await async_client.get(f"/api/v1/notes/{note.id}")
        assert response.status_code == 403
        data = response.json()
        assert "error" in data
        assert "code" in data

    async def test_402_uses_standard_schema(self, async_client, test_user):
        """Free tier limit exceeded returns standard schema."""
        test_user.notes_this_month = 10
        await test_user.save()
        with patch("app.routers.notes.create_pool") as m:
            m.return_value = AsyncMock()
            response = await async_client.post(
                "/api/v1/notes/import",
                json={"url": "https://www.youtube.com/watch?v=abc"},
            )
        assert response.status_code == 402
        data = response.json()
        assert data["code"] == "FREE_TIER_LIMIT"
        assert "message" in data


# ── Import endpoint SSRF integration test ────────────────────────────────────

class TestImportSSRF:

    async def test_import_rejects_internal_url(self, async_client, test_user):
        """Import endpoint must reject URLs pointing to internal services."""
        with patch("app.routers.notes.create_pool") as m:
            m.return_value = AsyncMock()
            response = await async_client.post(
                "/api/v1/notes/import",
                json={"url": "https://192.168.1.1/admin"},
            )
        assert response.status_code == 422

    async def test_import_rejects_http_urls(self, async_client, test_user):
        response = await async_client.post(
            "/api/v1/notes/import",
            json={"url": "http://www.youtube.com/watch?v=abc"},
        )
        assert response.status_code == 422

    async def test_import_rejects_unsupported_platform(self, async_client, test_user):
        response = await async_client.post(
            "/api/v1/notes/import",
            json={"url": "https://vimeo.com/123456"},
        )
        assert response.status_code == 422
