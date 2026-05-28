"""
Pytest configuration and fixtures for ReelMind API tests.
Uses mongomock-motor for in-memory MongoDB — no real Atlas connection needed.
"""
import asyncio
from typing import AsyncGenerator
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from beanie import init_beanie
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from mongomock_motor import AsyncMongoMockClient

from app.models.collection import CollectionDocument
from app.models.job import JobDocument
from app.models.note import NoteDocument
from app.models.user import UserDocument

# ── Test constants ────────────────────────────────────────────────────────────

TEST_CLERK_ID = "user_test_clerk123"
TEST_EMAIL = "test@reelmind.app"
TEST_USER_ID = "507f1f77bcf86cd799439011"


# ── Event loop ────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def event_loop_policy():
    return asyncio.DefaultEventLoopPolicy()


# ── In-memory MongoDB ─────────────────────────────────────────────────────────

@pytest_asyncio.fixture(autouse=True)
async def init_test_db() -> AsyncGenerator[None, None]:
    """
    Bootstrap Beanie with mongomock for every test.
    Each test gets a fresh in-memory database.
    """
    client = AsyncMongoMockClient()
    await init_beanie(
        database=client["reelmind_test"],
        document_models=[NoteDocument, CollectionDocument, UserDocument, JobDocument],
    )
    yield
    # mongomock resets automatically between fixture instances


# ── Test user ─────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def test_user() -> UserDocument:
    """Insert and return a test UserDocument."""
    user = UserDocument(
        clerk_id=TEST_CLERK_ID,
        email=TEST_EMAIL,
        first_name="Test",
        last_name="User",
    )
    await user.insert()
    return user


@pytest_asyncio.fixture
async def test_pro_user() -> UserDocument:
    """Insert and return a Pro-tier test UserDocument."""
    from datetime import datetime, timezone, timedelta
    user = UserDocument(
        clerk_id="user_pro_clerk456",
        email="pro@reelmind.app",
        tier="pro",
        stripe_customer_id="cus_test123",
        stripe_subscription_id="sub_test123",
        subscription_started_at=datetime.now(timezone.utc),
        subscription_ends_at=datetime.now(timezone.utc) + timedelta(days=30),
    )
    await user.insert()
    return user


# ── Test note ─────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def test_note(test_user: UserDocument) -> NoteDocument:
    """Insert and return a complete test NoteDocument."""
    from app.models.note import ActionItem, KeyPoint, NoteStatus, Platform, Quote

    note = NoteDocument(
        owner_id=test_user.clerk_id,
        source_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        platform=Platform.youtube,
        title="Test Video Title",
        thumbnail_url="https://pub-test.r2.dev/thumbnails/test.jpg",
        duration_seconds=212,
        duration_formatted="3:32",
        tldr="This is a test TL;DR summary of the video content.",
        key_points=[
            KeyPoint(text="First key point", timestamp="0:30", timestamp_seconds=30),
            KeyPoint(text="Second key point", timestamp="1:15", timestamp_seconds=75),
        ],
        quotes=[
            Quote(text="This is a notable quote from the video.", timestamp="2:00", timestamp_seconds=120),
        ],
        action_items=[
            ActionItem(text="Do the first action item immediately"),
            ActionItem(text="Review the second action item this week"),
        ],
        tags=["productivity", "tutorial", "python"],
        transcript="Full transcript of the video goes here...",
        status=NoteStatus.complete,
    )
    await note.insert()
    return note


# ── Test collection ───────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def test_collection(test_user: UserDocument, test_note: NoteDocument) -> CollectionDocument:
    """Insert and return a test CollectionDocument."""
    collection = CollectionDocument(
        owner_id=test_user.clerk_id,
        name="Test Collection",
        description="A test collection",
        note_ids=[str(test_note.id)],
    )
    await collection.insert()
    return collection


# ── HTTP test client ──────────────────────────────────────────────────────────

@pytest.fixture
def mock_clerk_auth(test_user: UserDocument):
    """
    Patch Clerk JWT verification so tests don't need real tokens.
    Injects test_user's clerk_id into all authenticated requests.
    """
    with patch("app.auth.verify_jwt") as mock_verify, \
         patch("app.auth._extract_bearer_token") as mock_extract:
        mock_extract.return_value = "test_token"
        mock_verify.return_value = {"sub": test_user.clerk_id}
        yield


@pytest_asyncio.fixture
async def async_client(mock_clerk_auth) -> AsyncGenerator[AsyncClient, None]:
    """Async HTTP client for testing FastAPI endpoints."""
    from app.main import app
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"Authorization": "Bearer test_token"},
    ) as client:
        yield client


# ── Factories ─────────────────────────────────────────────────────────────────

class NoteFactory:
    """Helper to create test notes with custom fields."""

    @staticmethod
    async def create(owner_id: str, **kwargs) -> NoteDocument:
        from app.models.note import NoteStatus, Platform
        defaults = {
            "source_url": "https://www.youtube.com/watch?v=test123",
            "platform": Platform.youtube,
            "title": "Factory Test Note",
            "tldr": "A factory-generated test note.",
            "tags": ["test"],
            "status": NoteStatus.complete,
        }
        defaults.update(kwargs)
        note = NoteDocument(owner_id=owner_id, **defaults)
        await note.insert()
        return note


@pytest.fixture
def note_factory() -> type[NoteFactory]:
    return NoteFactory
