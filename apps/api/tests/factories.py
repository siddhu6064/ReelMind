"""
Test factories using Faker.
Import these in any test file for consistent, realistic test data.

Usage:
    from tests.factories import NoteFactory, UserFactory, CollectionFactory, JobFactory

    user = await UserFactory.create()
    note = await NoteFactory.create(owner_id=user.clerk_id)
    collection = await CollectionFactory.create(owner_id=user.clerk_id, note_ids=[str(note.id)])
"""
import random
import string
from datetime import datetime, timezone, timedelta

from faker import Faker

from app.models.collection import CollectionDocument, SmartRules
from app.models.job import JobDocument
from app.models.note import (
    ActionItem,
    KeyPoint,
    NoteDocument,
    NoteStatus,
    Platform,
    Quote,
    RawMetadata,
)
from app.models.user import UserDocument

fake = Faker()

# ── Helpers ───────────────────────────────────────────────────────────────────

def _rand_clerk_id() -> str:
    suffix = "".join(random.choices(string.ascii_letters + string.digits, k=20))
    return f"user_{suffix}"


def _rand_timestamp_seconds(max_seconds: int = 600) -> int:
    return random.randint(10, max_seconds)


def _seconds_to_timestamp(s: int) -> str:
    m, sec = divmod(s, 60)
    if m >= 60:
        h, m = divmod(m, 60)
        return f"{h}:{m:02d}:{sec:02d}"
    return f"{m}:{sec:02d}"


def _rand_embedding() -> list[float]:
    """Generate a random 1536-dim unit vector for testing."""
    vec = [random.gauss(0, 1) for _ in range(1536)]
    magnitude = sum(x ** 2 for x in vec) ** 0.5
    return [round(x / magnitude, 6) for x in vec]


PLATFORMS = [p.value for p in Platform if p != Platform.unknown]
PLATFORM_URLS = {
    "youtube":   "https://www.youtube.com/watch?v={}",
    "instagram": "https://www.instagram.com/reel/{}/",
    "tiktok":    "https://www.tiktok.com/@creator/video/{}",
    "twitter":   "https://twitter.com/user/status/{}",
    "facebook":  "https://www.facebook.com/watch/?v={}",
}
SAMPLE_TAGS = [
    "productivity", "python", "cooking", "fitness", "finance", "startup",
    "design", "marketing", "travel", "health", "programming", "business",
    "tutorial", "review", "motivation", "mindset", "technology", "music",
]


# ── UserFactory ───────────────────────────────────────────────────────────────

class UserFactory:

    @staticmethod
    async def create(**kwargs) -> UserDocument:
        defaults: dict = {
            "clerk_id": _rand_clerk_id(),
            "email": fake.unique.email(),
            "first_name": fake.first_name(),
            "last_name": fake.last_name(),
        }
        defaults.update(kwargs)
        user = UserDocument(**defaults)
        await user.insert()
        return user

    @staticmethod
    async def create_pro(**kwargs) -> UserDocument:
        now = datetime.now(timezone.utc)
        kwargs.setdefault("tier", "pro")
        kwargs.setdefault("stripe_customer_id", f"cus_{fake.lexify('?' * 14)}")
        kwargs.setdefault("stripe_subscription_id", f"sub_{fake.lexify('?' * 14)}")
        kwargs.setdefault("subscription_started_at", now)
        kwargs.setdefault("subscription_ends_at", now + timedelta(days=30))
        return await UserFactory.create(**kwargs)

    @staticmethod
    async def create_at_limit(**kwargs) -> UserDocument:
        """Create a free-tier user who has hit their 10-note monthly limit."""
        kwargs.setdefault("notes_this_month", 10)
        return await UserFactory.create(**kwargs)


# ── NoteFactory ───────────────────────────────────────────────────────────────

class NoteFactory:

    @staticmethod
    def build_key_points(count: int = 4, max_duration: int = 600) -> list[KeyPoint]:
        timestamps_s = sorted(
            random.sample(range(10, max_duration - 10), min(count, max_duration // 30))
        )
        return [
            KeyPoint(
                text=fake.sentence(nb_words=random.randint(8, 16)).rstrip("."),
                timestamp=_seconds_to_timestamp(ts),
                timestamp_seconds=ts,
            )
            for ts in timestamps_s
        ]

    @staticmethod
    def build_quotes(count: int = 1) -> list[Quote]:
        return [
            Quote(
                text=fake.sentence(nb_words=random.randint(10, 20)).rstrip("."),
                speaker=fake.name() if random.random() > 0.5 else None,
            )
            for _ in range(count)
        ]

    @staticmethod
    def build_action_items(count: int = 3) -> list[ActionItem]:
        verbs = ["Review", "Try", "Implement", "Learn", "Practice", "Build", "Research", "Set up"]
        return [
            ActionItem(text=f"{random.choice(verbs)} {fake.sentence(nb_words=5).rstrip('.')}")
            for _ in range(count)
        ]

    @staticmethod
    async def create(owner_id: str, **kwargs) -> NoteDocument:
        platform = kwargs.pop("platform", random.choice(PLATFORMS))
        video_id = fake.lexify("?" * 11)
        duration = kwargs.pop("duration_seconds", random.randint(60, 3600))

        defaults: dict = {
            "source_url": PLATFORM_URLS[platform].format(video_id),
            "platform": Platform(platform),
            "title": fake.sentence(nb_words=random.randint(5, 10)).rstrip("."),
            "thumbnail_url": f"https://pub-test.r2.dev/thumbnails/{video_id}.jpg",
            "duration_seconds": duration,
            "duration_formatted": _seconds_to_timestamp(duration),
            "tldr": fake.paragraph(nb_sentences=3),
            "key_points": NoteFactory.build_key_points(
                count=random.randint(3, 6), max_duration=duration
            ),
            "quotes": NoteFactory.build_quotes(count=random.randint(0, 2)),
            "action_items": NoteFactory.build_action_items(count=random.randint(2, 4)),
            "tags": random.sample(SAMPLE_TAGS, k=random.randint(3, 6)),
            "transcript": fake.text(max_nb_chars=2000),
            "embeddings": _rand_embedding(),
            "status": NoteStatus.complete,
            "raw_metadata": RawMetadata(
                original_title=fake.sentence(nb_words=6).rstrip("."),
                channel_name=f"{fake.name()} Channel",
                caption_source=random.choice(["official_captions", "whisper"]),
            ),
        }
        defaults.update(kwargs)
        note = NoteDocument(owner_id=owner_id, **defaults)
        await note.insert()
        return note

    @staticmethod
    async def create_pending(owner_id: str, **kwargs) -> NoteDocument:
        kwargs["status"] = NoteStatus.pending
        kwargs["tldr"] = ""
        kwargs["key_points"] = []
        kwargs["action_items"] = []
        kwargs["embeddings"] = []
        return await NoteFactory.create(owner_id=owner_id, **kwargs)

    @staticmethod
    async def create_batch(owner_id: str, count: int, **kwargs) -> list[NoteDocument]:
        notes = []
        for _ in range(count):
            note = await NoteFactory.create(owner_id=owner_id, **kwargs)
            notes.append(note)
        return notes


# ── CollectionFactory ─────────────────────────────────────────────────────────

class CollectionFactory:

    @staticmethod
    async def create(owner_id: str, **kwargs) -> CollectionDocument:
        defaults: dict = {
            "name": fake.bs().title()[:80],
            "description": fake.sentence(),
            "note_ids": [],
        }
        defaults.update(kwargs)
        collection = CollectionDocument(owner_id=owner_id, **defaults)
        await collection.insert()
        return collection

    @staticmethod
    async def create_smart(owner_id: str, tags: list[str], **kwargs) -> CollectionDocument:
        kwargs["is_smart_collection"] = True
        kwargs["smart_rules"] = SmartRules(tags=tags)
        kwargs.setdefault("name", f"Smart: {', '.join(tags[:2])}")
        return await CollectionFactory.create(owner_id=owner_id, **kwargs)


# ── JobFactory ────────────────────────────────────────────────────────────────

class JobFactory:

    @staticmethod
    async def create(note_id: str, owner_id: str, **kwargs) -> JobDocument:
        defaults: dict = {
            "status": "queued",
            "current_stage": "queued",
        }
        defaults.update(kwargs)
        job = JobDocument(note_id=note_id, owner_id=owner_id, **defaults)
        await job.insert()
        return job

    @staticmethod
    async def create_running(note_id: str, owner_id: str, **kwargs) -> JobDocument:
        job = await JobFactory.create(note_id=note_id, owner_id=owner_id, **kwargs)
        await job.mark_running()
        return job

    @staticmethod
    async def create_done(note_id: str, owner_id: str, **kwargs) -> JobDocument:
        job = await JobFactory.create(note_id=note_id, owner_id=owner_id, **kwargs)
        await job.mark_running()
        await job.mark_done()
        return job
