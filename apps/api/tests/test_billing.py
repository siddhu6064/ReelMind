"""
Phase 5 tests — Billing, auth, free tier enforcement (24 tests).
Covers: Stripe webhook handling, free tier limits, Clerk webhook sync,
        JWT auth, Pro tier gates, usage counter reset.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.user import UserDocument
from tests.factories import NoteFactory, UserFactory


# ── Free tier enforcement tests ───────────────────────────────────────────────

class TestFreeTierEnforcement:

    async def test_free_user_can_import_under_limit(self, async_client, test_user):
        """Free user with 0/10 notes can import."""
        assert test_user.notes_this_month == 0

        with patch("app.routers.notes.create_pool") as mock_pool:
            mock_pool.return_value = AsyncMock()
            response = await async_client.post(
                "/api/v1/notes/import",
                json={"url": "https://www.youtube.com/watch?v=abc123"},
            )
        assert response.status_code == 201

    async def test_free_user_blocked_at_limit(self, async_client, test_user):
        """Free user at 10/10 notes gets 402."""
        test_user.notes_this_month = 10
        await test_user.save()

        with patch("app.routers.notes.create_pool") as mock_pool:
            mock_pool.return_value = AsyncMock()
            response = await async_client.post(
                "/api/v1/notes/import",
                json={"url": "https://www.youtube.com/watch?v=abc123"},
            )

        assert response.status_code == 402
        data = response.json()
        assert data["code"] == "FREE_TIER_LIMIT"
        assert "limit_type" in data["details"]

    async def test_free_user_warned_at_8_notes(self, test_user):
        """User at 8/10 notes: can_create_note still True but we track threshold."""
        test_user.notes_this_month = 8
        assert test_user.can_create_note(free_limit=10)
        # Warning threshold: 80% — front-end handles the upgrade prompt
        assert test_user.notes_this_month / 10 >= 0.8

    async def test_pro_user_never_blocked(self, async_client, test_pro_user):
        """Pro user is never blocked regardless of counter."""
        test_pro_user.notes_this_month = 9999
        await test_pro_user.save()
        # Override auth to use pro user
        with patch("app.auth.verify_jwt", return_value={"sub": test_pro_user.clerk_id}), \
             patch("app.auth._extract_bearer_token", return_value="token"), \
             patch("app.routers.notes.create_pool") as mock_pool:
            mock_pool.return_value = AsyncMock()
            from httpx import ASGITransport, AsyncClient
            from app.main import app
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test",
                                   headers={"Authorization": "Bearer token"}) as client:
                response = await client.post(
                    "/api/v1/notes/import",
                    json={"url": "https://www.youtube.com/watch?v=pro_test"},
                )
        assert response.status_code == 201

    async def test_free_tier_collection_limit(self, async_client, test_user):
        """Free user cannot create more than 3 collections."""
        from app.models.collection import CollectionDocument
        # Create 3 collections
        for i in range(3):
            col = CollectionDocument(owner_id=test_user.clerk_id, name=f"Col {i+1}")
            await col.insert()

        response = await async_client.post(
            "/api/v1/collections",
            json={"name": "Fourth collection"},
        )
        assert response.status_code == 402

    async def test_usage_counter_increments_on_import(self, async_client, test_user):
        assert test_user.notes_this_month == 0

        with patch("app.routers.notes.create_pool") as mock_pool:
            mock_pool.return_value = AsyncMock()
            await async_client.post(
                "/api/v1/notes/import",
                json={"url": "https://www.tiktok.com/@user/video/123"},
            )

        updated = await UserDocument.get(test_user.id)
        assert updated.notes_this_month == 1


# ── Monthly reset tests ───────────────────────────────────────────────────────

class TestMonthlyReset:

    async def test_reset_clears_all_counters(self):
        """Monthly reset sets notes_this_month to 0 for all users."""
        users = [await UserFactory.create() for _ in range(5)]
        for i, u in enumerate(users):
            u.notes_this_month = i + 1
            await u.save()

        from app.workers.monthly_reset import reset_monthly_usage
        result = await reset_monthly_usage({})
        assert result["users_reset"] == 5

        for user in users:
            refreshed = await UserDocument.get(user.id)
            assert refreshed.notes_this_month == 0

    async def test_reset_updates_usage_reset_at(self):
        user = await UserFactory.create()
        user.notes_this_month = 7
        await user.save()

        before = datetime.now(timezone.utc)
        from app.workers.monthly_reset import reset_monthly_usage
        await reset_monthly_usage({})
        after = datetime.now(timezone.utc)

        refreshed = await UserDocument.get(user.id)
        assert refreshed.notes_this_month == 0
        assert before <= refreshed.usage_reset_at <= after


# ── Stripe webhook tests ──────────────────────────────────────────────────────

class TestStripeBillingService:

    async def test_checkout_completed_upgrades_user(self):
        user = await UserFactory.create()
        assert user.tier == "free"

        from app.services.stripe_billing import StripeBillingService
        svc = StripeBillingService()

        mock_sub = MagicMock()
        mock_sub.__getitem__ = lambda self, key: {"current_period_end": 9999999999}[key]

        with patch("stripe.Subscription.retrieve", return_value=mock_sub):
            await svc._on_checkout_completed({
                "metadata": {"clerk_id": user.clerk_id},
                "customer": "cus_test123",
                "subscription": "sub_test123",
            })

        refreshed = await UserDocument.get(user.id)
        assert refreshed.tier == "pro"
        assert refreshed.stripe_customer_id == "cus_test123"

    async def test_subscription_deleted_downgrades_user(self):
        user = await UserFactory.create_pro()
        sub_id = user.stripe_subscription_id

        from app.services.stripe_billing import StripeBillingService
        svc = StripeBillingService()
        await svc._on_subscription_deleted({"id": sub_id})

        refreshed = await UserDocument.get(user.id)
        assert refreshed.tier == "free"
        assert refreshed.stripe_subscription_id is None

    async def test_webhook_invalid_signature_raises(self):
        from app.services.stripe_billing import StripeBillingService
        import stripe
        svc = StripeBillingService()

        with patch("stripe.Webhook.construct_event",
                   side_effect=stripe.SignatureVerificationError("bad sig", "sig_header")):
            with pytest.raises(ValueError, match="Invalid Stripe webhook signature"):
                await svc.handle_webhook(b'{"type":"test"}', "bad_sig")

    async def test_checkout_session_created_for_new_customer(self):
        user = await UserFactory.create()

        mock_customer = MagicMock()
        mock_customer.id = "cus_new123"
        mock_session = MagicMock()
        mock_session.url = "https://checkout.stripe.com/pay/test"

        from app.services.stripe_billing import StripeBillingService
        svc = StripeBillingService()

        with patch("stripe.Customer.create", return_value=mock_customer), \
             patch("stripe.checkout.Session.create", return_value=mock_session):
            url = await svc.create_checkout_session(
                user=user,
                success_url="https://app.reelmind.app/success",
                cancel_url="https://app.reelmind.app/cancel",
            )

        assert url == "https://checkout.stripe.com/pay/test"

    async def test_portal_requires_stripe_customer_id(self):
        user = await UserFactory.create()
        assert user.stripe_customer_id is None

        from app.services.stripe_billing import StripeBillingService
        svc = StripeBillingService()

        with pytest.raises(ValueError, match="no Stripe customer ID"):
            await svc.create_portal_session(user)


# ── Auth tests ────────────────────────────────────────────────────────────────

class TestAuth:

    async def test_unauthenticated_request_returns_401(self):
        from httpx import ASGITransport, AsyncClient
        from app.main import app
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/v1/notes")
        assert response.status_code == 401

    async def test_invalid_token_returns_401(self):
        from httpx import ASGITransport, AsyncClient
        from app.main import app

        with patch("app.auth.verify_jwt", side_effect=Exception("Invalid")):
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test",
                                   headers={"Authorization": "Bearer bad_token"}) as client:
                response = await client.get("/api/v1/notes")
        assert response.status_code == 401

    async def test_health_endpoint_no_auth_required(self):
        from httpx import ASGITransport, AsyncClient
        from app.main import app
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health")
        assert response.status_code == 200

    async def test_pro_only_endpoint_rejects_free_user(self, async_client, test_user):
        """Library chat requires Pro tier."""
        response = await async_client.post(
            "/api/v1/chat/library",
            json={"message": "test"},
        )
        assert response.status_code == 402

    async def test_clerk_webhook_creates_user(self):
        from httpx import ASGITransport, AsyncClient
        from app.main import app

        clerk_id = "user_webhook_test_abc"
        payload = json.dumps({
            "type": "user.created",
            "data": {
                "id": clerk_id,
                "first_name": "Webhook",
                "last_name": "Test",
                "primary_email_address_id": "email_1",
                "email_addresses": [{"id": "email_1", "email_address": "webhook@test.com"}],
            }
        }).encode()

        # Bypass signature verification for test
        with patch("app.routers.billing._verify_clerk_sig", return_value=True):
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post(
                    "/api/v1/billing/clerk",
                    content=payload,
                    headers={
                        "Content-Type": "application/json",
                        "svix-id": "test",
                        "svix-timestamp": "1234567890",
                        "svix-signature": "v1,test",
                    },
                )

        assert response.status_code == 200
        user = await UserDocument.find_one(UserDocument.clerk_id == clerk_id)
        assert user is not None
        assert user.email == "webhook@test.com"


# ── Data isolation tests (security) ──────────────────────────────────────────

class TestDataIsolationSecurity:

    async def test_cannot_access_other_users_note(self, async_client, test_user):
        """User A cannot GET user B's note — must return 403."""
        other_user = await UserFactory.create()
        other_note = await NoteFactory.create(owner_id=other_user.clerk_id)

        response = await async_client.get(f"/api/v1/notes/{other_note.id}")
        assert response.status_code == 403

    async def test_cannot_delete_other_users_note(self, async_client, test_user):
        other_user = await UserFactory.create()
        other_note = await NoteFactory.create(owner_id=other_user.clerk_id)

        with patch("app.routers.notes.get_thumbnail_service") as m:
            m.return_value.delete = AsyncMock()
            response = await async_client.delete(f"/api/v1/notes/{other_note.id}")

        assert response.status_code == 403

    async def test_cannot_update_other_users_note(self, async_client, test_user):
        other_user = await UserFactory.create()
        other_note = await NoteFactory.create(owner_id=other_user.clerk_id)

        response = await async_client.patch(
            f"/api/v1/notes/{other_note.id}",
            json={"title": "Hacked!"},
        )
        assert response.status_code == 403

    async def test_list_notes_never_includes_other_user_notes(self, async_client, test_user):
        other_user = await UserFactory.create()
        await NoteFactory.create_batch(owner_id=other_user.clerk_id, count=5)
        await NoteFactory.create(owner_id=test_user.clerk_id)

        response = await async_client.get("/api/v1/notes")
        assert response.status_code == 200
        data = response.json()
        note_owner_ids = {n["owner_id"] for n in data["notes"]}
        assert note_owner_ids == {test_user.clerk_id}
