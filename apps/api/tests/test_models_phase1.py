"""
Phase 1 integration tests — data model validation.
Covers: NoteDocument, CollectionDocument, UserDocument, JobDocument
"""
import pytest
from datetime import datetime, timezone

from app.models.collection import CollectionDocument, SmartRules
from app.models.job import JobDocument
from app.models.note import ActionItem, KeyPoint, NoteDocument, NoteStatus, Platform, Quote
from app.models.user import UserDocument


# ── NoteDocument tests ────────────────────────────────────────────────────────

class TestNoteDocument:

    async def test_create_minimal_note(self):
        note = NoteDocument(
            owner_id="user_test123",
            source_url="https://www.youtube.com/watch?v=abc",
        )
        await note.insert()
        assert note.id is not None
        assert note.status == NoteStatus.pending
        assert note.platform == Platform.unknown

    async def test_create_full_note(self, test_note: NoteDocument):
        assert test_note.id is not None
        assert test_note.status == NoteStatus.complete
        assert len(test_note.key_points) == 2
        assert len(test_note.action_items) == 2
        assert len(test_note.tags) == 3

    async def test_key_point_timestamp_validation(self):
        """Valid timestamp formats: MM:SS and HH:MM:SS."""
        kp_mmss = KeyPoint(text="Point A", timestamp="3:45", timestamp_seconds=225)
        kp_hhmmss = KeyPoint(text="Point B", timestamp="1:23:45", timestamp_seconds=5025)
        assert kp_mmss.timestamp == "3:45"
        assert kp_hhmmss.timestamp == "1:23:45"

    async def test_key_point_invalid_timestamp(self):
        with pytest.raises(Exception):
            KeyPoint(text="Bad point", timestamp="invalid", timestamp_seconds=0)

    async def test_note_status_transitions(self, test_user: UserDocument):
        note = NoteDocument(
            owner_id=test_user.clerk_id,
            source_url="https://www.youtube.com/watch?v=xyz",
        )
        await note.insert()

        await note.mark_processing()
        assert note.status == NoteStatus.processing

        await note.mark_complete()
        assert note.status == NoteStatus.complete
        assert note.processed_at is not None

    async def test_note_mark_failed(self, test_user: UserDocument):
        note = NoteDocument(
            owner_id=test_user.clerk_id,
            source_url="https://www.tiktok.com/@user/video/123",
            platform=Platform.tiktok,
        )
        await note.insert()
        await note.mark_failed("Whisper API timeout")
        assert note.status == NoteStatus.failed
        assert note.error_message == "Whisper API timeout"

    async def test_get_embed_text(self, test_note: NoteDocument):
        embed_text = test_note.get_embed_text()
        assert "Test Video Title" in embed_text
        assert "First key point" in embed_text
        assert "productivity" in embed_text
        assert len(embed_text) > 0

    async def test_note_query_by_owner(self, test_user: UserDocument, test_note: NoteDocument):
        """Verify owner-scoped queries work correctly."""
        notes = await NoteDocument.find(
            NoteDocument.owner_id == test_user.clerk_id
        ).to_list()
        assert len(notes) == 1
        assert str(notes[0].id) == str(test_note.id)

    async def test_note_query_does_not_leak_across_users(self, test_note: NoteDocument):
        """Critical: a different user must not see another user's notes."""
        other_user_notes = await NoteDocument.find(
            NoteDocument.owner_id == "user_other_person"
        ).to_list()
        assert len(other_user_notes) == 0

    async def test_note_tag_filtering(self, test_user: UserDocument):
        """Notes can be filtered by tags."""
        note1 = NoteDocument(
            owner_id=test_user.clerk_id,
            source_url="https://youtube.com/watch?v=aaa",
            tags=["cooking", "italian"],
        )
        note2 = NoteDocument(
            owner_id=test_user.clerk_id,
            source_url="https://youtube.com/watch?v=bbb",
            tags=["fitness", "workout"],
        )
        await note1.insert()
        await note2.insert()

        cooking_notes = await NoteDocument.find(
            NoteDocument.owner_id == test_user.clerk_id,
            {"tags": "cooking"},
        ).to_list()
        assert len(cooking_notes) == 1

    async def test_embeddings_field(self, test_user: UserDocument):
        """Embeddings field accepts 1536-dim float list."""
        embeddings = [0.1] * 1536
        note = NoteDocument(
            owner_id=test_user.clerk_id,
            source_url="https://youtube.com/watch?v=embed_test",
            embeddings=embeddings,
        )
        await note.insert()

        fetched = await NoteDocument.get(note.id)
        assert fetched is not None
        assert len(fetched.embeddings) == 1536


# ── CollectionDocument tests ──────────────────────────────────────────────────

class TestCollectionDocument:

    async def test_create_collection(self, test_user: UserDocument):
        collection = CollectionDocument(
            owner_id=test_user.clerk_id,
            name="My Python Notes",
        )
        await collection.insert()
        assert collection.id is not None
        assert collection.note_count() == 0
        assert not collection.is_smart_collection

    async def test_add_remove_note(self, test_collection: CollectionDocument, test_note: NoteDocument):
        note_id = str(test_note.id)
        assert test_collection.contains_note(note_id)

        await test_collection.remove_note(note_id)
        assert not test_collection.contains_note(note_id)
        assert test_collection.note_count() == 0

        await test_collection.add_note(note_id)
        assert test_collection.contains_note(note_id)
        assert test_collection.note_count() == 1

    async def test_add_note_idempotent(self, test_collection: CollectionDocument, test_note: NoteDocument):
        """Adding the same note twice should not duplicate."""
        note_id = str(test_note.id)
        initial_count = test_collection.note_count()
        await test_collection.add_note(note_id)
        assert test_collection.note_count() == initial_count

    async def test_smart_collection_rules(self, test_user: UserDocument):
        smart = CollectionDocument(
            owner_id=test_user.clerk_id,
            name="All Python Content",
            is_smart_collection=True,
            smart_rules=SmartRules(tags=["python", "programming"], platforms=["youtube"]),
        )
        await smart.insert()
        assert smart.is_smart_collection
        assert "python" in smart.smart_rules.tags

    async def test_collection_name_max_length(self, test_user: UserDocument):
        with pytest.raises(Exception):
            CollectionDocument(
                owner_id=test_user.clerk_id,
                name="x" * 101,  # exceeds max_length=100
            )

    async def test_collections_scoped_to_owner(self, test_user: UserDocument, test_collection: CollectionDocument):
        other_collections = await CollectionDocument.find(
            CollectionDocument.owner_id == "user_other"
        ).to_list()
        assert len(other_collections) == 0

        my_collections = await CollectionDocument.find(
            CollectionDocument.owner_id == test_user.clerk_id
        ).to_list()
        assert len(my_collections) == 1


# ── UserDocument tests ────────────────────────────────────────────────────────

class TestUserDocument:

    async def test_create_user(self):
        user = UserDocument(
            clerk_id="user_newclerk789",
            email="new@reelmind.app",
        )
        await user.insert()
        assert user.tier == "free"
        assert user.notes_this_month == 0

    async def test_free_tier_note_limit(self, test_user: UserDocument):
        """Free user can create notes up to the limit."""
        assert test_user.can_create_note(free_limit=10)

        test_user.notes_this_month = 10
        assert not test_user.can_create_note(free_limit=10)

    async def test_pro_user_unlimited_notes(self, test_pro_user: UserDocument):
        """Pro user is never blocked regardless of counter."""
        test_pro_user.notes_this_month = 999
        assert test_pro_user.can_create_note(free_limit=10)

    async def test_increment_note_count(self, test_user: UserDocument):
        await test_user.increment_note_count()
        assert test_user.notes_this_month == 1

    async def test_reset_monthly_usage(self, test_user: UserDocument):
        test_user.notes_this_month = 8
        await test_user.save()
        await test_user.reset_monthly_usage()
        assert test_user.notes_this_month == 0

    async def test_upgrade_to_pro(self, test_user: UserDocument):
        await test_user.upgrade_to_pro(
            stripe_customer_id="cus_abc123",
            stripe_subscription_id="sub_abc123",
        )
        assert test_user.tier == "pro"
        assert test_user.is_pro()
        assert test_user.stripe_customer_id == "cus_abc123"

    async def test_downgrade_to_free(self, test_pro_user: UserDocument):
        await test_pro_user.downgrade_to_free()
        assert test_pro_user.tier == "free"
        assert not test_pro_user.is_pro()
        assert test_pro_user.stripe_subscription_id is None

    async def test_add_push_token(self, test_user: UserDocument):
        await test_user.add_push_token("ExponentPushToken[abc123]")
        assert "ExponentPushToken[abc123]" in test_user.expo_push_tokens

        # Idempotent
        await test_user.add_push_token("ExponentPushToken[abc123]")
        assert len(test_user.expo_push_tokens) == 1


# ── JobDocument tests ─────────────────────────────────────────────────────────

class TestJobDocument:

    async def test_create_job(self, test_note: NoteDocument, test_user: UserDocument):
        job = JobDocument(
            note_id=str(test_note.id),
            owner_id=test_user.clerk_id,
        )
        await job.insert()
        assert job.status == "queued"
        assert job.retry_count == 0
        assert job.can_retry()

    async def test_job_status_transitions(self, test_note: NoteDocument, test_user: UserDocument):
        job = JobDocument(
            note_id=str(test_note.id),
            owner_id=test_user.clerk_id,
        )
        await job.insert()

        await job.mark_running()
        assert job.status == "running"
        assert job.started_at is not None

        await job.mark_done()
        assert job.status == "done"
        assert job.completed_at is not None

    async def test_job_retry_logic(self, test_note: NoteDocument, test_user: UserDocument):
        job = JobDocument(
            note_id=str(test_note.id),
            owner_id=test_user.clerk_id,
            max_retries=3,
        )
        await job.insert()

        await job.mark_retry("Whisper timeout")
        assert job.retry_count == 1
        assert job.status == "queued"
        assert len(job.error_log) == 1
        assert job.can_retry()

        await job.mark_retry("Whisper timeout again")
        await job.mark_retry("Third failure")
        assert job.retry_count == 3
        assert not job.can_retry()

    async def test_job_update_stage(self, test_note: NoteDocument, test_user: UserDocument):
        job = JobDocument(
            note_id=str(test_note.id),
            owner_id=test_user.clerk_id,
        )
        await job.insert()
        await job.update_stage("transcribing")
        assert job.current_stage == "transcribing"

    async def test_health_endpoint(self, async_client):
        response = await async_client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
