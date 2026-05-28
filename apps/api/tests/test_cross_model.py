"""
Phase 2 integration tests — Cross-model & data isolation (10 tests)
Verifies that the full data model graph works together correctly,
and that user data is strictly isolated.
"""
import pytest

from app.models.collection import CollectionDocument
from app.models.job import JobDocument
from app.models.note import NoteDocument, NoteStatus
from tests.factories import (
    CollectionFactory,
    JobFactory,
    NoteFactory,
    UserFactory,
)


class TestDataIsolation:
    """
    CRITICAL: No user must ever be able to access another user's data.
    These tests verify owner_id scoping at the query layer.
    """

    async def test_notes_isolated_between_users(self):
        user_a = await UserFactory.create()
        user_b = await UserFactory.create()

        await NoteFactory.create_batch(owner_id=user_a.clerk_id, count=4)
        await NoteFactory.create_batch(owner_id=user_b.clerk_id, count=2)

        a_notes = await NoteDocument.find(NoteDocument.owner_id == user_a.clerk_id).to_list()
        b_notes = await NoteDocument.find(NoteDocument.owner_id == user_b.clerk_id).to_list()

        assert len(a_notes) == 4
        assert len(b_notes) == 2
        a_ids = {str(n.id) for n in a_notes}
        b_ids = {str(n.id) for n in b_notes}
        assert a_ids.isdisjoint(b_ids)

    async def test_collections_isolated_between_users(self):
        user_a = await UserFactory.create()
        user_b = await UserFactory.create()

        await CollectionFactory.create(owner_id=user_a.clerk_id, name="A1")
        await CollectionFactory.create(owner_id=user_a.clerk_id, name="A2")
        await CollectionFactory.create(owner_id=user_b.clerk_id, name="B1")

        a_cols = await CollectionDocument.find(
            CollectionDocument.owner_id == user_a.clerk_id
        ).to_list()
        b_cols = await CollectionDocument.find(
            CollectionDocument.owner_id == user_b.clerk_id
        ).to_list()

        assert len(a_cols) == 2
        assert len(b_cols) == 1

    async def test_jobs_isolated_between_users(self):
        user_a = await UserFactory.create()
        user_b = await UserFactory.create()

        note_a = await NoteFactory.create(owner_id=user_a.clerk_id)
        note_b = await NoteFactory.create(owner_id=user_b.clerk_id)

        await JobFactory.create(note_id=str(note_a.id), owner_id=user_a.clerk_id)
        await JobFactory.create(note_id=str(note_b.id), owner_id=user_b.clerk_id)

        a_jobs = await JobDocument.find(JobDocument.owner_id == user_a.clerk_id).to_list()
        b_jobs = await JobDocument.find(JobDocument.owner_id == user_b.clerk_id).to_list()

        assert len(a_jobs) == 1
        assert len(b_jobs) == 1
        assert a_jobs[0].note_id != b_jobs[0].note_id

    async def test_empty_library_for_new_user(self):
        user = await UserFactory.create()
        notes = await NoteDocument.find(NoteDocument.owner_id == user.clerk_id).to_list()
        assert len(notes) == 0

    async def test_user_cannot_see_others_note_by_id(self):
        user_a = await UserFactory.create()
        user_b = await UserFactory.create()

        note_a = await NoteFactory.create(owner_id=user_a.clerk_id)

        # Direct get() returns note (no owner check at DB level)
        # — owner check must be enforced at API router level (tested in Phase 4)
        # But scoped query for user_b should return nothing
        b_note = await NoteDocument.find_one(
            NoteDocument.id == note_a.id,
            NoteDocument.owner_id == user_b.clerk_id,
        )
        assert b_note is None


class TestNoteCollectionRelationship:

    async def test_note_can_belong_to_multiple_collections(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)
        note_id = str(note.id)

        col_a = await CollectionFactory.create(owner_id=user.clerk_id, name="A", note_ids=[note_id])
        col_b = await CollectionFactory.create(owner_id=user.clerk_id, name="B", note_ids=[note_id])

        assert col_a.contains_note(note_id)
        assert col_b.contains_note(note_id)

    async def test_deleting_note_from_collection_does_not_delete_note(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)
        col = await CollectionFactory.create(
            owner_id=user.clerk_id,
            note_ids=[str(note.id)],
        )

        await col.remove_note(str(note.id))
        assert col.note_count() == 0

        # Note still exists
        still_exists = await NoteDocument.get(note.id)
        assert still_exists is not None

    async def test_collection_with_all_user_notes(self):
        user = await UserFactory.create()
        notes = await NoteFactory.create_batch(owner_id=user.clerk_id, count=5)
        note_ids = [str(n.id) for n in notes]

        col = await CollectionFactory.create(
            owner_id=user.clerk_id,
            name="All Notes",
            note_ids=note_ids,
        )
        assert col.note_count() == 5


class TestNoteJobRelationship:

    async def test_one_job_per_note(self):
        user = await UserFactory.create()
        note = await NoteFactory.create_pending(owner_id=user.clerk_id)
        job = await JobFactory.create(note_id=str(note.id), owner_id=user.clerk_id)

        fetched_job = await JobDocument.find_one(JobDocument.note_id == str(note.id))
        assert fetched_job is not None
        assert str(fetched_job.id) == str(job.id)

    async def test_job_completion_updates_note_independently(self):
        """Job and Note statuses are updated independently by the worker."""
        user = await UserFactory.create()
        note = await NoteFactory.create_pending(owner_id=user.clerk_id)
        job = await JobFactory.create(note_id=str(note.id), owner_id=user.clerk_id)

        # Simulate worker flow
        await note.mark_processing()
        await job.mark_running()

        assert note.status == NoteStatus.processing
        assert job.status == "running"

        await note.mark_complete()
        await job.mark_done()

        assert note.status == NoteStatus.complete
        assert job.status == "done"


class TestFactories:
    """Verify the test factories themselves produce valid documents."""

    async def test_user_factory_creates_unique_users(self):
        users = [await UserFactory.create() for _ in range(5)]
        clerk_ids = [u.clerk_id for u in users]
        assert len(set(clerk_ids)) == 5

    async def test_note_factory_creates_complete_note(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)

        assert note.status == NoteStatus.complete
        assert len(note.key_points) >= 1
        assert len(note.action_items) >= 1
        assert len(note.tags) >= 1
        assert len(note.embeddings) == 1536

    async def test_note_factory_batch(self):
        user = await UserFactory.create()
        notes = await NoteFactory.create_batch(owner_id=user.clerk_id, count=10)
        assert len(notes) == 10

    async def test_collection_factory_defaults(self):
        user = await UserFactory.create()
        col = await CollectionFactory.create(owner_id=user.clerk_id)
        assert col.id is not None
        assert col.name != ""

    async def test_job_factory_done(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)
        job = await JobFactory.create_done(note_id=str(note.id), owner_id=user.clerk_id)
        assert job.status == "done"
        assert job.completed_at is not None
