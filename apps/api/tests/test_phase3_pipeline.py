"""
Phase 3 tests — AI pipeline (mocked external services).
Tests: URL detection, adapter routing, note generator, embedding service,
       WebSocket manager, process_note pipeline integration.
All OpenAI + yt-dlp calls are mocked — no real API calls in CI.
"""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.note import NoteDocument, NoteStatus, Platform
from app.services.adapters import detect_platform, get_adapter, is_supported_url
from app.services.adapters.base import VideoMetadata
from app.services.websocket import ConnectionManager
from tests.factories import NoteFactory, UserFactory


# ── URL detection tests ───────────────────────────────────────────────────────

class TestURLDetection:

    def test_detects_youtube_watch(self):
        assert detect_platform("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == Platform.youtube

    def test_detects_youtube_short(self):
        assert detect_platform("https://youtu.be/dQw4w9WgXcQ") == Platform.youtube

    def test_detects_youtube_shorts(self):
        assert detect_platform("https://www.youtube.com/shorts/abc123") == Platform.youtube

    def test_detects_instagram(self):
        assert detect_platform("https://www.instagram.com/reel/ABC123/") == Platform.instagram

    def test_detects_tiktok(self):
        assert detect_platform("https://www.tiktok.com/@creator/video/7123456789") == Platform.tiktok

    def test_detects_twitter(self):
        assert detect_platform("https://twitter.com/user/status/123456789") == Platform.twitter

    def test_detects_x_com(self):
        assert detect_platform("https://x.com/user/status/123456789") == Platform.twitter

    def test_detects_facebook(self):
        assert detect_platform("https://www.facebook.com/watch/?v=123456789") == Platform.facebook

    def test_detects_fb_watch(self):
        assert detect_platform("https://fb.watch/abc123/") == Platform.facebook

    def test_unknown_platform(self):
        assert detect_platform("https://www.vimeo.com/12345") == Platform.unknown

    def test_is_supported_youtube(self):
        assert is_supported_url("https://www.youtube.com/watch?v=abc") is True

    def test_is_not_supported_vimeo(self):
        assert is_supported_url("https://vimeo.com/12345") is False

    def test_is_not_supported_random(self):
        assert is_supported_url("https://www.google.com") is False

    def test_get_adapter_youtube(self):
        from app.services.adapters.youtube import YouTubeAdapter
        adapter = get_adapter("https://www.youtube.com/watch?v=test")
        assert isinstance(adapter, YouTubeAdapter)

    def test_get_adapter_tiktok(self):
        from app.services.adapters.tiktok import TikTokAdapter
        adapter = get_adapter("https://www.tiktok.com/@user/video/123")
        assert isinstance(adapter, TikTokAdapter)

    def test_get_adapter_unsupported_raises(self):
        with pytest.raises(ValueError, match="No adapter found"):
            get_adapter("https://vimeo.com/12345")


# ── Note generator tests ──────────────────────────────────────────────────────

class TestNoteGenerator:

    @pytest.fixture
    def mock_gpt4o_response(self):
        """Valid GPT-4o JSON response fixture."""
        return json.dumps({
            "tldr": "A comprehensive guide to compound interest showing how starting early beats contributing more.",
            "key_points": [
                {"text": "Starting 10 years earlier doubles your outcome", "timestamp": "2:30", "timestamp_seconds": 150},
                {"text": "The rule of 72 lets you estimate doubling time", "timestamp": "5:15", "timestamp_seconds": 315},
                {"text": "Compound frequency matters far less than rate and time", "timestamp": "9:00", "timestamp_seconds": 540},
            ],
            "quotes": [
                {"text": "Time in market beats timing the market.", "speaker": None, "timestamp": "12:00", "timestamp_seconds": 720}
            ],
            "action_items": [
                "Open a retirement account this week",
                "Set up automatic monthly contributions",
                "Calculate your rule-of-72 doubling time",
            ],
            "suggested_tags": ["finance", "investing", "compound-interest", "personal-finance"]
        })

    async def test_generate_returns_note_output(self, mock_gpt4o_response):
        from app.services.note_generator import get_note_generator

        mock_completion = MagicMock()
        mock_completion.choices = [MagicMock(message=MagicMock(content=mock_gpt4o_response))]
        mock_completion.usage = MagicMock(prompt_tokens=500, completion_tokens=200)

        with patch("app.services.note_generator.AsyncOpenAI") as MockClient:
            instance = MockClient.return_value
            instance.chat.completions.create = AsyncMock(return_value=mock_completion)
            svc = get_note_generator()
            svc._client = instance

            output = await svc.generate(
                transcript="Full transcript of the video about compound interest...",
                title="How Compound Interest Works",
                duration_seconds=900,
                platform="youtube",
            )

        assert output.tldr != ""
        assert len(output.key_points) == 3
        assert len(output.action_items) == 3
        assert "finance" in output.suggested_tags

    async def test_to_note_fields_clamps_timestamps(self, mock_gpt4o_response):
        from app.services.note_generator import get_note_generator, NoteOutput

        output = NoteOutput(
            tldr="Test tldr",
            key_points=[
                {"text": "Point A", "timestamp": "0:30", "timestamp_seconds": 30},
                {"text": "Point B", "timestamp": "99:99", "timestamp_seconds": 9999},  # over duration
            ],
            quotes=[],
            action_items=["Do something"],
            suggested_tags=["test"],
        )

        svc = get_note_generator()
        fields = svc.to_note_fields(output, video_duration_seconds=120)

        assert fields["key_points"][0].timestamp_seconds == 30
        assert fields["key_points"][1].timestamp_seconds <= 119  # clamped

    async def test_parse_invalid_json_raises(self):
        from app.services.note_generator import get_note_generator
        svc = get_note_generator()
        with pytest.raises(ValueError, match="invalid JSON"):
            svc._parse_and_validate("this is not json at all", "Test Title")

    async def test_tags_normalized_lowercase(self, mock_gpt4o_response):
        from app.services.note_generator import get_note_generator, NoteOutput

        output = NoteOutput(
            tldr="test",
            key_points=[{"text": "p", "timestamp": "0:01", "timestamp_seconds": 1}],
            quotes=[],
            action_items=["Do it"],
            suggested_tags=["Finance", "INVESTING", "Personal Finance"],
        )
        svc = get_note_generator()
        fields = svc.to_note_fields(output, 300)
        assert all(t == t.lower() for t in fields["tags"])
        assert "personal-finance" in fields["tags"]


# ── Embedding service tests ───────────────────────────────────────────────────

class TestEmbeddingService:

    async def test_embed_text_returns_1536_dims(self):
        from app.services.embedding import get_embedding_service

        mock_embedding = [0.001] * 1536
        mock_response = MagicMock()
        mock_response.data = [MagicMock(embedding=mock_embedding)]

        with patch("app.services.embedding.AsyncOpenAI") as MockClient:
            instance = MockClient.return_value
            instance.embeddings.create = AsyncMock(return_value=mock_response)
            svc = get_embedding_service()
            svc._client = instance

            vector = await svc.embed_text("test text about investing and finance")

        assert len(vector) == 1536

    async def test_embed_text_safe_returns_empty_on_failure(self):
        from app.services.embedding import EmbeddingService
        svc = EmbeddingService()

        with patch.object(svc, "embed_text", AsyncMock(side_effect=Exception("API down"))):
            vector = await svc.embed_text_safe("test")

        assert vector == []

    async def test_embed_empty_text_returns_empty(self):
        from app.services.embedding import get_embedding_service
        svc = get_embedding_service()
        vector = await svc.embed_text_safe("")
        assert vector == []


# ── WebSocket manager tests ───────────────────────────────────────────────────

class TestWebSocketManager:

    async def test_connect_and_disconnect(self):
        manager = ConnectionManager()
        mock_ws = AsyncMock()
        mock_ws.accept = AsyncMock()

        await manager.connect(mock_ws, "user_abc")
        assert manager.connection_count() == 1
        assert manager.active_user_count() == 1

        manager.disconnect(mock_ws, "user_abc")
        assert manager.connection_count() == 0
        assert manager.active_user_count() == 0

    async def test_send_progress_event(self):
        manager = ConnectionManager()
        mock_ws = AsyncMock()
        mock_ws.accept = AsyncMock()

        await manager.connect(mock_ws, "user_abc")
        await manager.send_progress("user_abc", "transcribing", "job_1", "note_1")

        mock_ws.send_text.assert_called_once()
        sent = json.loads(mock_ws.send_text.call_args[0][0])
        assert sent["type"] == "progress"
        assert sent["stage"] == "transcribing"

    async def test_send_note_ready_event(self):
        manager = ConnectionManager()
        mock_ws = AsyncMock()
        mock_ws.accept = AsyncMock()

        await manager.connect(mock_ws, "user_abc")
        await manager.send_note_ready("user_abc", "note_1", "job_1")

        sent = json.loads(mock_ws.send_text.call_args[0][0])
        assert sent["type"] == "note_ready"
        assert sent["note_id"] == "note_1"

    async def test_send_error_event(self):
        manager = ConnectionManager()
        mock_ws = AsyncMock()
        mock_ws.accept = AsyncMock()

        await manager.connect(mock_ws, "user_abc")
        await manager.send_error("user_abc", "note_1", "Whisper API failed")

        sent = json.loads(mock_ws.send_text.call_args[0][0])
        assert sent["type"] == "error"
        assert "Whisper" in sent["message"]

    async def test_dead_connection_cleaned_up(self):
        manager = ConnectionManager()
        mock_ws = AsyncMock()
        mock_ws.accept = AsyncMock()
        mock_ws.send_text = AsyncMock(side_effect=Exception("Connection closed"))

        await manager.connect(mock_ws, "user_abc")
        await manager.send_progress("user_abc", "stage", "job", "note")

        # Dead connection should be removed
        assert manager.connection_count() == 0

    async def test_multiple_connections_same_user(self):
        manager = ConnectionManager()
        ws1, ws2 = AsyncMock(), AsyncMock()
        ws1.accept, ws2.accept = AsyncMock(), AsyncMock()

        await manager.connect(ws1, "user_abc")
        await manager.connect(ws2, "user_abc")

        assert manager.connection_count() == 2
        assert manager.active_user_count() == 1

        await manager.send_progress("user_abc", "stage", "job", "note")
        assert ws1.send_text.call_count == 1
        assert ws2.send_text.call_count == 1


# ── Import endpoint tests ─────────────────────────────────────────────────────

class TestImportEndpoint:

    async def test_import_valid_youtube_url(self, async_client, test_user):
        with patch("app.routers.notes.create_pool") as mock_pool:
            mock_redis = AsyncMock()
            mock_pool.return_value = mock_redis

            response = await async_client.post(
                "/api/v1/notes/import",
                json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
            )

        assert response.status_code == 201
        data = response.json()
        assert "note_id" in data
        assert "job_id" in data
        assert data["platform"] == "youtube"

    async def test_import_unsupported_url_returns_422(self, async_client):
        response = await async_client.post(
            "/api/v1/notes/import",
            json={"url": "https://vimeo.com/12345"},
        )
        assert response.status_code == 422

    async def test_import_invalid_url_returns_422(self, async_client):
        response = await async_client.post(
            "/api/v1/notes/import",
            json={"url": "not-a-url-at-all"},
        )
        assert response.status_code == 422

    async def test_import_creates_note_and_job_in_db(self, async_client, test_user):
        with patch("app.routers.notes.create_pool") as mock_pool:
            mock_redis = AsyncMock()
            mock_pool.return_value = mock_redis

            response = await async_client.post(
                "/api/v1/notes/import",
                json={"url": "https://www.tiktok.com/@user/video/7123456789"},
            )

        assert response.status_code == 201
        note_id = response.json()["note_id"]

        from beanie import PydanticObjectId
        note = await NoteDocument.get(PydanticObjectId(note_id))
        assert note is not None
        assert note.status == NoteStatus.pending
        assert note.owner_id == test_user.clerk_id

    async def test_import_free_tier_limit_enforced(self, async_client, test_user):
        test_user.notes_this_month = 10
        await test_user.save()

        with patch("app.routers.notes.create_pool") as mock_pool:
            mock_pool.return_value = AsyncMock()
            response = await async_client.post(
                "/api/v1/notes/import",
                json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
            )

        assert response.status_code == 402
        assert "FREE_TIER_LIMIT" in response.json()["code"]


# ── Notes CRUD endpoint tests ─────────────────────────────────────────────────

class TestNotesCRUD:

    async def test_list_notes_returns_users_notes(self, async_client, test_user, test_note):
        response = await async_client.get("/api/v1/notes")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 1
        assert any(n["id"] == str(test_note.id) for n in data["notes"])

    async def test_get_note_by_id(self, async_client, test_user, test_note):
        response = await async_client.get(f"/api/v1/notes/{test_note.id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(test_note.id)
        assert data["title"] == test_note.title
        assert "key_points" in data
        assert "action_items" in data

    async def test_get_note_not_found(self, async_client):
        response = await async_client.get("/api/v1/notes/000000000000000000000000")
        assert response.status_code == 404

    async def test_update_note_title(self, async_client, test_note):
        response = await async_client.patch(
            f"/api/v1/notes/{test_note.id}",
            json={"title": "Updated Title"},
        )
        assert response.status_code == 200
        assert response.json()["title"] == "Updated Title"

    async def test_update_note_tags(self, async_client, test_note):
        response = await async_client.patch(
            f"/api/v1/notes/{test_note.id}",
            json={"tags": ["new-tag", "another-tag"]},
        )
        assert response.status_code == 200
        assert "new-tag" in response.json()["tags"]

    async def test_update_note_tags_lowercased(self, async_client, test_note):
        response = await async_client.patch(
            f"/api/v1/notes/{test_note.id}",
            json={"tags": ["UPPERCASE", "MixedCase"]},
        )
        tags = response.json()["tags"]
        assert all(t == t.lower() for t in tags)

    async def test_delete_note(self, async_client, test_user, test_note):
        note_id = str(test_note.id)
        with patch("app.routers.notes.get_thumbnail_service") as mock_thumb:
            mock_thumb.return_value.delete = AsyncMock()
            response = await async_client.delete(f"/api/v1/notes/{note_id}")

        assert response.status_code == 204

        from beanie import PydanticObjectId
        deleted = await NoteDocument.get(PydanticObjectId(note_id))
        assert deleted is None

    async def test_export_markdown(self, async_client, test_note):
        response = await async_client.get(f"/api/v1/notes/{test_note.id}/export/markdown")
        assert response.status_code == 200
        assert "text/markdown" in response.headers["content-type"]
        content = response.text
        assert test_note.title in content
        assert "## TL;DR" in content
        assert "## Key Points" in content
        assert "## Action Items" in content
