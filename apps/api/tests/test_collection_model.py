"""
Phase 2 integration tests — CollectionDocument (15 tests)
Covers: creation, note membership, smart rules, owner isolation,
        idempotent operations, name validation.
"""
import pytest

from app.models.collection import CollectionDocument, SmartRules
from tests.factories import CollectionFactory, NoteFactory, UserFactory


class TestCollectionCreation:

    async def test_create_manual_collection(self):
        user = await UserFactory.create()
        col = await CollectionFactory.create(owner_id=user.clerk_id, name="My Notes")

        assert col.id is not None
        assert col.name == "My Notes"
        assert not col.is_smart_collection
        assert col.note_count() == 0

    async def test_create_collection_with_notes(self):
        user = await UserFactory.create()
        notes = await NoteFactory.create_batch(owner_id=user.clerk_id, count=3)
        note_ids = [str(n.id) for n in notes]

        col = await CollectionFactory.create(
            owner_id=user.clerk_id,
            name="With Notes",
            note_ids=note_ids,
        )
        assert col.note_count() == 3
        for nid in note_ids:
            assert col.contains_note(nid)

    async def test_create_smart_collection(self):
        user = await UserFactory.create()
        col = await CollectionFactory.create_smart(
            owner_id=user.clerk_id,
            tags=["python", "programming"],
        )
        assert col.is_smart_collection
        assert "python" in col.smart_rules.tags
        assert "programming" in col.smart_rules.tags

    async def test_collection_name_max_length_rejected(self):
        user = await UserFactory.create()
        with pytest.raises(Exception):
            CollectionDocument(
                owner_id=user.clerk_id,
                name="x" * 101,
            )

    async def test_collection_description_max_length_rejected(self):
        user = await UserFactory.create()
        with pytest.raises(Exception):
            CollectionDocument(
                owner_id=user.clerk_id,
                name="Valid Name",
                description="d" * 501,
            )

    async def test_collection_emoji_field(self):
        user = await UserFactory.create()
        col = await CollectionFactory.create(owner_id=user.clerk_id, name="Cooking", emoji="🍳")
        assert col.emoji == "🍳"

    async def test_cover_image_url_optional(self):
        user = await UserFactory.create()
        col = await CollectionFactory.create(owner_id=user.clerk_id, name="No Cover")
        assert col.cover_image_url is None


class TestCollectionMembership:

    async def test_add_note_to_collection(self):
        user = await UserFactory.create()
        col = await CollectionFactory.create(owner_id=user.clerk_id, name="Empty")
        note = await NoteFactory.create(owner_id=user.clerk_id)

        await col.add_note(str(note.id))
        assert col.contains_note(str(note.id))
        assert col.note_count() == 1

    async def test_add_note_is_idempotent(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)
        col = await CollectionFactory.create(
            owner_id=user.clerk_id,
            note_ids=[str(note.id)],
        )
        initial_count = col.note_count()

        await col.add_note(str(note.id))
        assert col.note_count() == initial_count

    async def test_remove_note_from_collection(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)
        col = await CollectionFactory.create(
            owner_id=user.clerk_id,
            note_ids=[str(note.id)],
        )
        assert col.note_count() == 1

        await col.remove_note(str(note.id))
        assert col.note_count() == 0
        assert not col.contains_note(str(note.id))

    async def test_remove_nonexistent_note_is_safe(self):
        user = await UserFactory.create()
        col = await CollectionFactory.create(owner_id=user.clerk_id, name="Empty")
        await col.remove_note("nonexistent_id_abc")  # should not raise
        assert col.note_count() == 0

    async def test_add_multiple_notes(self):
        user = await UserFactory.create()
        notes = await NoteFactory.create_batch(owner_id=user.clerk_id, count=5)
        col = await CollectionFactory.create(owner_id=user.clerk_id, name="Multi")

        for note in notes:
            await col.add_note(str(note.id))

        assert col.note_count() == 5
        for note in notes:
            assert col.contains_note(str(note.id))


class TestCollectionQueries:

    async def test_collections_scoped_to_owner(self):
        user_a = await UserFactory.create()
        user_b = await UserFactory.create()

        await CollectionFactory.create(owner_id=user_a.clerk_id, name="A's Collection")
        await CollectionFactory.create(owner_id=user_a.clerk_id, name="A's Second")
        await CollectionFactory.create(owner_id=user_b.clerk_id, name="B's Collection")

        a_cols = await CollectionDocument.find(
            CollectionDocument.owner_id == user_a.clerk_id
        ).to_list()
        b_cols = await CollectionDocument.find(
            CollectionDocument.owner_id == user_b.clerk_id
        ).to_list()

        assert len(a_cols) == 2
        assert len(b_cols) == 1

    async def test_collection_persisted_and_fetchable(self):
        user = await UserFactory.create()
        col = await CollectionFactory.create(owner_id=user.clerk_id, name="Persist Test")

        fetched = await CollectionDocument.get(col.id)
        assert fetched is not None
        assert fetched.name == "Persist Test"
        assert str(fetched.owner_id) == user.clerk_id

    async def test_smart_rules_persisted(self):
        user = await UserFactory.create()
        col = await CollectionFactory.create_smart(
            owner_id=user.clerk_id,
            tags=["finance", "investing"],
        )

        fetched = await CollectionDocument.get(col.id)
        assert fetched is not None
        assert fetched.is_smart_collection
        assert "finance" in fetched.smart_rules.tags
