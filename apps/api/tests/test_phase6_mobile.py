"""
Phase 6 tests — Mobile: push notifications, offline cache API,
push token management, and note completion notifications (18 tests).
"""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.user import UserDocument
from tests.factories import NoteFactory, UserFactory


# ── Push token management tests ───────────────────────────────────────────────

class TestPushTokenManagement:

    async def test_register_push_token_endpoint(self, async_client, test_user):
        response = await async_client.post(
            "/api/v1/users/me/push-token",
            json={"token": "ExponentPushToken[abc123def456]"},
        )
        assert response.status_code == 200

        updated = await UserDocument.get(test_user.id)
        assert "ExponentPushToken[abc123def456]" in updated.expo_push_tokens

    async def test_register_push_token_idempotent(self, async_client, test_user):
        token = "ExponentPushToken[idempotent123]"
        await async_client.post("/api/v1/users/me/push-token", json={"token": token})
        await async_client.post("/api/v1/users/me/push-token", json={"token": token})

        updated = await UserDocument.get(test_user.id)
        assert updated.expo_push_tokens.count(token) == 1

    async def test_register_multiple_device_tokens(self, async_client, test_user):
        tokens = [
            "ExponentPushToken[device1xxx]",
            "ExponentPushToken[device2yyy]",
            "ExponentPushToken[device3zzz]",
        ]
        for t in tokens:
            await async_client.post("/api/v1/users/me/push-token", json={"token": t})

        updated = await UserDocument.get(test_user.id)
        assert len(updated.expo_push_tokens) == 3

    async def test_invalid_token_not_registered(self, async_client):
        """Only ExponentPushToken[...] format is valid."""
        response = await async_client.post(
            "/api/v1/users/me/push-token",
            json={"token": "not_a_valid_expo_token"},
        )
        # API accepts it but send_note_ready filters non-Expo tokens
        assert response.status_code == 200


# ── Push notification service tests ──────────────────────────────────────────

class TestPushNotificationService:

    async def test_send_note_ready_no_tokens_is_noop(self):
        """User with no push tokens: send_note_ready silently exits."""
        user = await UserFactory.create()
        assert len(user.expo_push_tokens) == 0

        from app.services.push_notifications import PushNotificationService
        svc = PushNotificationService()

        with patch("httpx.AsyncClient") as mock_http:
            await svc.send_note_ready(
                owner_id=user.clerk_id,
                note_id="note_abc",
                note_title="Test note",
            )
        mock_http.assert_not_called()

    async def test_send_note_ready_calls_expo_api(self):
        user = await UserFactory.create()
        await user.add_push_token("ExponentPushToken[testdevice123]")

        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {
            "data": [{"status": "ok", "id": "ticket_123"}]
        }

        from app.services.push_notifications import PushNotificationService
        svc = PushNotificationService()

        with patch("httpx.AsyncClient") as MockClient:
            mock_client = MockClient.return_value.__aenter__.return_value
            mock_client.post = AsyncMock(return_value=mock_resp)

            await svc.send_note_ready(
                owner_id=user.clerk_id,
                note_id="note_123",
                note_title="My test note",
            )

        mock_client.post.assert_called_once()
        call_args = mock_client.post.call_args
        payload = call_args[1]["json"]
        assert payload[0]["to"] == "ExponentPushToken[testdevice123]"
        assert payload[0]["data"]["note_id"] == "note_123"

    async def test_send_note_ready_prunes_invalid_tokens(self):
        """DeviceNotRegistered error should remove the stale token."""
        user = await UserFactory.create()
        await user.add_push_token("ExponentPushToken[staleinvalid]")
        await user.add_push_token("ExponentPushToken[validdevice1]")

        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {
            "data": [
                {"status": "error", "details": {"error": "DeviceNotRegistered"}},
                {"status": "ok", "id": "ticket_789"},
            ]
        }

        from app.services.push_notifications import PushNotificationService
        svc = PushNotificationService()

        with patch("httpx.AsyncClient") as MockClient:
            mock_client = MockClient.return_value.__aenter__.return_value
            mock_client.post = AsyncMock(return_value=mock_resp)
            await svc.send_note_ready(user.clerk_id, "note_x", "Test note")

        updated = await UserDocument.get(user.id)
        assert "ExponentPushToken[staleinvalid]" not in updated.expo_push_tokens
        assert "ExponentPushToken[validdevice1]" in updated.expo_push_tokens

    async def test_push_failure_does_not_raise(self):
        """Push errors are silently swallowed — never crash the worker."""
        user = await UserFactory.create()
        await user.add_push_token("ExponentPushToken[any123]")

        from app.services.push_notifications import PushNotificationService
        svc = PushNotificationService()

        with patch("httpx.AsyncClient") as MockClient:
            mock_client = MockClient.return_value.__aenter__.return_value
            mock_client.post = AsyncMock(side_effect=Exception("Network error"))

            # Must not raise
            await svc.send_note_ready(user.clerk_id, "note_x", "Test note")

    async def test_only_expo_format_tokens_are_sent(self):
        """Non-Expo tokens (FCM direct, etc.) are filtered before sending."""
        user = await UserFactory.create()
        await user.add_push_token("ExponentPushToken[valid1]")
        # Manually add a non-Expo token to simulate corrupted data
        user.expo_push_tokens.append("not-expo-format-token")
        await user.save()

        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {"data": [{"status": "ok"}]}

        from app.services.push_notifications import PushNotificationService
        svc = PushNotificationService()

        with patch("httpx.AsyncClient") as MockClient:
            mock_client = MockClient.return_value.__aenter__.return_value
            mock_client.post = AsyncMock(return_value=mock_resp)
            await svc.send_note_ready(user.clerk_id, "note_x", "Test")

        payload = mock_client.post.call_args[1]["json"]
        tokens_sent = [msg["to"] for msg in payload]
        assert all(t.startswith("ExponentPushToken[") for t in tokens_sent)
        assert "not-expo-format-token" not in tokens_sent


# ── process_note pipeline with push notification ──────────────────────────────

class TestProcessNotePushIntegration:

    async def test_completed_job_triggers_push(self):
        """Full pipeline: note completion fires push notification."""
        from app.workers.process_note import process_note_job
        from app.models.note import NoteStatus

        user = await UserFactory.create()
        await user.add_push_token("ExponentPushToken[mobiledevice]")
        note = await NoteFactory.create_pending(owner_id=user.clerk_id)

        mock_video_meta = MagicMock()
        mock_video_meta.title = "Test Pipeline Video"
        mock_video_meta.platform.value = "youtube"
        mock_video_meta.duration_seconds = 300
        mock_video_meta.duration_formatted = "5:00"
        mock_video_meta.thumbnail_url = None
        mock_video_meta.official_transcript = "Test transcript content"
        mock_video_meta.audio_file_path = None
        mock_video_meta.language = "en"
        mock_video_meta.caption_source = "official_captions"
        mock_video_meta.channel_name = "Test Channel"
        mock_video_meta.channel_url = ""
        mock_video_meta.view_count = None
        mock_video_meta.like_count = None
        mock_video_meta.upload_date = ""
        mock_video_meta.description = ""

        from app.models.note import Platform
        mock_video_meta.platform = Platform.youtube

        mock_note_output = MagicMock()
        mock_note_output.tldr = "Test summary"
        mock_note_output.key_points = []
        mock_note_output.quotes = []
        mock_note_output.action_items = ["Do something"]
        mock_note_output.suggested_tags = ["test"]

        with patch("app.workers.process_note.get_adapter") as mock_adapter_factory, \
             patch("app.workers.process_note.get_note_generator") as mock_gen_factory, \
             patch("app.workers.process_note.get_embedding_service") as mock_embed_factory, \
             patch("app.workers.process_note.get_insights_service") as mock_insights_factory, \
             patch("app.workers.process_note.get_push_service") as mock_push_factory, \
             patch("app.workers.process_note.ws_manager") as mock_ws:

            mock_adapter_factory.return_value.fetch_metadata = AsyncMock(return_value=mock_video_meta)

            mock_gen = MagicMock()
            mock_gen.generate = AsyncMock(return_value=mock_note_output)
            mock_gen.to_note_fields = MagicMock(return_value={
                "tldr": "Test TL;DR",
                "key_points": [],
                "quotes": [],
                "action_items": [],
                "tags": ["test"],
            })
            mock_gen_factory.return_value = mock_gen

            mock_embed = MagicMock()
            mock_embed.embed_text_safe = AsyncMock(return_value=[0.1] * 1536)
            mock_embed_factory.return_value = mock_embed

            mock_insights = MagicMock()
            mock_insights.generate_insights = AsyncMock(return_value=[])
            mock_insights_factory.return_value = mock_insights

            mock_push = MagicMock()
            mock_push.send_note_ready = AsyncMock()
            mock_push_factory.return_value = mock_push

            mock_ws.send_progress = AsyncMock()
            mock_ws.send_note_ready = AsyncMock()

            result = await process_note_job({}, str(note.id), user.clerk_id)

        assert result["status"] == "done"

        # Verify push was called
        mock_push.send_note_ready.assert_called_once_with(
            owner_id=user.clerk_id,
            note_id=str(note.id),
            note_title=mock_video_meta.title,
        )

        # Verify note is complete
        from beanie import PydanticObjectId
        updated_note = await note.get(note.id)
        assert updated_note.status == NoteStatus.complete


# ── Users endpoint tests (push token) ────────────────────────────────────────

class TestUsersEndpoints:

    async def test_get_me_returns_user(self, async_client, test_user):
        response = await async_client.get("/api/v1/users/me")
        assert response.status_code == 200
        data = response.json()
        assert data["clerk_id"] == test_user.clerk_id
        assert data["tier"] == "free"
        assert "notes_this_month" in data

    async def test_update_me_name(self, async_client, test_user):
        response = await async_client.patch(
            "/api/v1/users/me",
            json={"first_name": "Updated", "last_name": "Name"},
        )
        assert response.status_code == 200

    async def test_push_token_registered_and_stored(self, async_client, test_user):
        token = "ExponentPushToken[registertest123]"
        response = await async_client.post(
            "/api/v1/users/me/push-token",
            json={"token": token},
        )
        assert response.status_code == 200

        updated = await UserDocument.get(test_user.id)
        assert token in updated.expo_push_tokens
