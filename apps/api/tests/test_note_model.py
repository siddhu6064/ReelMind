"""
Phase 2 integration tests — NoteDocument (20 tests)
Covers: field validation, status FSM, queries, tag filtering,
        embedding field, platform enum, embed text generation.
"""
import pytest
from datetime import datetime, timezone

from app.models.note import (
    ActionItem,
    KeyPoint,
    NoteDocument,
    NoteStatus,
    Platform,
    Quote,
    RawMetadata,
)
from tests.factories import NoteFactory, UserFactory


class TestNoteFieldValidation:

    async def test_note_requires_owner_id_and_url(self):
        """NoteDocument must have owner_id and source_url."""
        note = NoteDocument(
            owner_id="user_abc",
            source_url="https://www.youtube.com/watch?v=test",
        )
        await note.insert()
        assert note.id is not None

    async def test_note_default_status_is_pending(self):
        note = NoteDocument(owner_id="user_x", source_url="https://youtube.com/watch?v=x")
        await note.insert()
        assert note.status == NoteStatus.pending

    async def test_note_default_platform_is_unknown(self):
        note = NoteDocument(owner_id="user_x", source_url="https://youtube.com/watch?v=x")
        await note.insert()
        assert note.platform == Platform.unknown

    async def test_note_all_platforms_accepted(self):
        platforms = [Platform.youtube, Platform.instagram, Platform.tiktok,
                     Platform.twitter, Platform.facebook]
        for plat in platforms:
            note = NoteDocument(
                owner_id="user_x",
                source_url="https://example.com/video",
                platform=plat,
            )
            await note.insert()
            assert note.platform == plat

    async def test_keypoint_valid_timestamp_mmss(self):
        kp = KeyPoint(text="Key insight here", timestamp="3:45", timestamp_seconds=225)
        assert kp.timestamp == "3:45"
        assert kp.timestamp_seconds == 225

    async def test_keypoint_valid_timestamp_hhmmss(self):
        kp = KeyPoint(text="Another insight", timestamp="1:23:45", timestamp_seconds=5025)
        assert kp.timestamp == "1:23:45"

    async def test_keypoint_rejects_invalid_timestamp(self):
        with pytest.raises(Exception):
            KeyPoint(text="Bad", timestamp="invalid_time", timestamp_seconds=0)

    async def test_keypoint_rejects_negative_seconds(self):
        with pytest.raises(Exception):
            KeyPoint(text="Bad", timestamp="0:01", timestamp_seconds=-1)

    async def test_tldr_max_length(self):
        with pytest.raises(Exception):
            NoteDocument(
                owner_id="user_x",
                source_url="https://youtube.com/watch?v=x",
                tldr="a" * 601,  # exceeds max_length=600
            )

    async def test_action_item_completed_default_false(self):
        ai = ActionItem(text="Do something actionable")
        assert ai.completed is False

    async def test_quote_speaker_optional(self):
        q1 = Quote(text="A quote without speaker")
        assert q1.speaker is None

        q2 = Quote(text="A quote with speaker", speaker="Jane Doe")
        assert q2.speaker == "Jane Doe"

    async def test_note_stores_embeddings_1536_dim(self):
        embeddings = [0.001] * 1536
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id, embeddings=embeddings)

        fetched = await NoteDocument.get(note.id)
        assert fetched is not None
        assert len(fetched.embeddings) == 1536
        assert fetched.embeddings[0] == pytest.approx(0.001)

    async def test_note_empty_embeddings_allowed(self):
        """Notes can exist without embeddings (before processing)."""
        user = await UserFactory.create()
        note = await NoteFactory.create_pending(owner_id=user.clerk_id)
        assert note.embeddings == []


class TestNoteStatusFSM:

    async def test_pending_to_processing(self):
        user = await UserFactory.create()
        note = await NoteFactory.create_pending(owner_id=user.clerk_id)
        assert note.status == NoteStatus.pending

        await note.mark_processing()
        assert note.status == NoteStatus.processing
        assert note.updated_at is not None

    async def test_processing_to_complete(self):
        user = await UserFactory.create()
        note = await NoteFactory.create_pending(owner_id=user.clerk_id)
        await note.mark_processing()
        await note.mark_complete()

        assert note.status == NoteStatus.complete
        assert note.processed_at is not None
        assert note.processed_at <= datetime.now(timezone.utc)

    async def test_processing_to_failed(self):
        user = await UserFactory.create()
        note = await NoteFactory.create_pending(owner_id=user.clerk_id)
        await note.mark_processing()
        await note.mark_failed("OpenAI rate limit exceeded")

        assert note.status == NoteStatus.failed
        assert note.error_message == "OpenAI rate limit exceeded"

    async def test_failed_note_persisted_to_db(self):
        user = await UserFactory.create()
        note = await NoteFactory.create_pending(owner_id=user.clerk_id)
        await note.mark_failed("Whisper timeout")

        fetched = await NoteDocument.get(note.id)
        assert fetched is not None
        assert fetched.status == NoteStatus.failed
        assert fetched.error_message == "Whisper timeout"


class TestNoteQueries:

    async def test_find_notes_by_owner(self):
        user = await UserFactory.create()
        await NoteFactory.create_batch(owner_id=user.clerk_id, count=3)

        notes = await NoteDocument.find(
            NoteDocument.owner_id == user.clerk_id
        ).to_list()
        assert len(notes) == 3

    async def test_owner_isolation(self):
        user_a = await UserFactory.create()
        user_b = await UserFactory.create()

        await NoteFactory.create_batch(owner_id=user_a.clerk_id, count=5)
        await NoteFactory.create_batch(owner_id=user_b.clerk_id, count=2)

        a_notes = await NoteDocument.find(NoteDocument.owner_id == user_a.clerk_id).to_list()
        b_notes = await NoteDocument.find(NoteDocument.owner_id == user_b.clerk_id).to_list()

        assert len(a_notes) == 5
        assert len(b_notes) == 2

    async def test_filter_notes_by_tag(self):
        user = await UserFactory.create()
        note_py = await NoteFactory.create(owner_id=user.clerk_id, tags=["python", "tutorial"])
        note_ck = await NoteFactory.create(owner_id=user.clerk_id, tags=["cooking", "italian"])

        python_notes = await NoteDocument.find(
            NoteDocument.owner_id == user.clerk_id,
            {"tags": "python"},
        ).to_list()
        assert len(python_notes) == 1
        assert str(python_notes[0].id) == str(note_py.id)

    async def test_filter_notes_by_platform(self):
        user = await UserFactory.create()
        await NoteFactory.create(owner_id=user.clerk_id, platform="youtube")
        await NoteFactory.create(owner_id=user.clerk_id, platform="youtube")
        await NoteFactory.create(owner_id=user.clerk_id, platform="tiktok")

        yt_notes = await NoteDocument.find(
            NoteDocument.owner_id == user.clerk_id,
            NoteDocument.platform == Platform.youtube,
        ).to_list()
        assert len(yt_notes) == 2

    async def test_sort_notes_by_created_at_desc(self):
        from datetime import timedelta
        user = await UserFactory.create()
        now = datetime.now(timezone.utc)

        old_note = await NoteFactory.create(
            owner_id=user.clerk_id,
            created_at=now - timedelta(days=5),
        )
        new_note = await NoteFactory.create(
            owner_id=user.clerk_id,
            created_at=now,
        )

        notes = await NoteDocument.find(
            NoteDocument.owner_id == user.clerk_id
        ).sort(-NoteDocument.created_at).to_list()

        assert str(notes[0].id) == str(new_note.id)
        assert str(notes[1].id) == str(old_note.id)


class TestNoteEmbedText:

    async def test_embed_text_includes_all_fields(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)
        embed_text = note.get_embed_text()

        assert note.title in embed_text
        assert note.tldr in embed_text
        for kp in note.key_points:
            assert kp.text in embed_text
        for tag in note.tags:
            assert tag in embed_text

    async def test_embed_text_nonempty_for_complete_note(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)
        assert len(note.get_embed_text()) > 50

    async def test_embed_text_graceful_for_pending_note(self):
        user = await UserFactory.create()
        note = await NoteFactory.create_pending(owner_id=user.clerk_id)
        embed_text = note.get_embed_text()
        assert isinstance(embed_text, str)
