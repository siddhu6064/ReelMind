"""
Phase 2 integration tests — UserDocument (15 tests)
Covers: creation, tier logic, usage counters, Stripe fields,
        push tokens, Notion connection, monthly reset.
"""
import pytest
from datetime import datetime, timezone, timedelta

from app.models.user import UserDocument, NotionConnection
from tests.factories import UserFactory


class TestUserCreation:

    async def test_create_basic_user(self):
        user = await UserFactory.create()
        assert user.id is not None
        assert user.tier == "free"
        assert user.notes_this_month == 0
        assert not user.is_pro()

    async def test_create_user_unique_clerk_id(self):
        user1 = await UserFactory.create()
        user2 = await UserFactory.create()
        assert user1.clerk_id != user2.clerk_id

    async def test_user_defaults(self):
        user = await UserFactory.create()
        assert user.stripe_customer_id is None
        assert user.stripe_subscription_id is None
        assert user.notion is None
        assert user.expo_push_tokens == []
        assert user.preferences.auto_tag is True
        assert user.preferences.default_note_view == "grid"


class TestFreeTierEnforcement:

    async def test_free_user_can_create_note_under_limit(self):
        user = await UserFactory.create()
        assert user.can_create_note(free_limit=10)

    async def test_free_user_blocked_at_limit(self):
        user = await UserFactory.create()
        user.notes_this_month = 10
        assert not user.can_create_note(free_limit=10)

    async def test_free_user_blocked_over_limit(self):
        user = await UserFactory.create()
        user.notes_this_month = 15
        assert not user.can_create_note(free_limit=10)

    async def test_pro_user_always_allowed(self):
        user = await UserFactory.create_pro()
        user.notes_this_month = 9999
        assert user.can_create_note(free_limit=10)

    async def test_increment_note_count(self):
        user = await UserFactory.create()
        assert user.notes_this_month == 0

        await user.increment_note_count()
        assert user.notes_this_month == 1

        await user.increment_note_count()
        assert user.notes_this_month == 2

    async def test_increment_persisted_to_db(self):
        user = await UserFactory.create()
        await user.increment_note_count()
        await user.increment_note_count()

        fetched = await UserDocument.get(user.id)
        assert fetched is not None
        assert fetched.notes_this_month == 2

    async def test_monthly_reset(self):
        user = await UserFactory.create()
        user.notes_this_month = 8
        await user.save()

        await user.reset_monthly_usage()
        assert user.notes_this_month == 0

        fetched = await UserDocument.get(user.id)
        assert fetched is not None
        assert fetched.notes_this_month == 0


class TestSubscriptionManagement:

    async def test_upgrade_to_pro(self):
        user = await UserFactory.create()
        assert user.tier == "free"

        await user.upgrade_to_pro(
            stripe_customer_id="cus_abc123",
            stripe_subscription_id="sub_abc123",
        )
        assert user.tier == "pro"
        assert user.is_pro()
        assert user.stripe_customer_id == "cus_abc123"
        assert user.subscription_started_at is not None

    async def test_downgrade_to_free(self):
        user = await UserFactory.create_pro()
        assert user.is_pro()

        await user.downgrade_to_free()
        assert user.tier == "free"
        assert not user.is_pro()
        assert user.stripe_subscription_id is None
        assert user.subscription_ends_at is None

    async def test_pro_status_persisted(self):
        user = await UserFactory.create()
        await user.upgrade_to_pro("cus_test", "sub_test")

        fetched = await UserDocument.get(user.id)
        assert fetched is not None
        assert fetched.tier == "pro"
        assert fetched.stripe_customer_id == "cus_test"


class TestPushTokens:

    async def test_add_push_token(self):
        user = await UserFactory.create()
        token = "ExponentPushToken[xxxxxxxxxxxxxxxxxxxxxx]"
        await user.add_push_token(token)
        assert token in user.expo_push_tokens

    async def test_add_push_token_idempotent(self):
        user = await UserFactory.create()
        token = "ExponentPushToken[xxxxxxxxxxxxxxxxxxxxxx]"
        await user.add_push_token(token)
        await user.add_push_token(token)
        assert user.expo_push_tokens.count(token) == 1

    async def test_multiple_push_tokens_different_devices(self):
        user = await UserFactory.create()
        await user.add_push_token("ExponentPushToken[device_1]")
        await user.add_push_token("ExponentPushToken[device_2]")
        assert len(user.expo_push_tokens) == 2
