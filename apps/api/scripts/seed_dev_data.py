"""
scripts/seed_dev_data.py

Seeds the local development database with realistic test data.
Useful for UI development without needing to run the full AI pipeline.

Usage:
    cd apps/api
    source .venv/bin/activate
    ENVIRONMENT=development python scripts/seed_dev_data.py

    # Reset and re-seed:
    python scripts/seed_dev_data.py --reset
"""
import asyncio
import random
import sys
from datetime import datetime, timezone, timedelta

sys.path.insert(0, ".")

SEED_CLERK_ID = "user_dev_seed_clerk123"
SEED_EMAIL = "dev@reelmind.local"

SAMPLE_NOTES = [
    {
        "source_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "platform": "youtube",
        "title": "How to Build a SaaS in 30 Days",
        "tldr": "A step-by-step breakdown of launching a profitable SaaS product within a single month, covering validation, development, and go-to-market strategies.",
        "key_points": [
            {"text": "Validate your idea with 10 paying customers before writing a line of code", "timestamp": "2:15", "timestamp_seconds": 135},
            {"text": "Use no-code tools for your MVP to ship in days, not weeks", "timestamp": "8:40", "timestamp_seconds": 520},
            {"text": "Charge from day one — free users give feedback, paying users give revenue", "timestamp": "15:22", "timestamp_seconds": 922},
            {"text": "Your first 100 customers should come from direct outreach, not marketing", "timestamp": "22:10", "timestamp_seconds": 1330},
        ],
        "quotes": [
            {"text": "The best time to charge for your product is before you build it.", "timestamp": "5:10", "timestamp_seconds": 310},
        ],
        "action_items": [
            {"text": "List 3 problems you personally experience and would pay to solve"},
            {"text": "Message 10 potential users this week to validate the top problem"},
            {"text": "Set up a Stripe account and create a $49/month pricing page before writing code"},
        ],
        "tags": ["saas", "entrepreneurship", "startup", "business", "revenue"],
        "duration_seconds": 2134,
    },
    {
        "source_url": "https://www.youtube.com/watch?v=abc123",
        "platform": "youtube",
        "title": "The Ultimate Guide to Sourdough Bread",
        "tldr": "Master the art of sourdough from starter creation to perfectly scored loaves, with troubleshooting tips for common failures.",
        "key_points": [
            {"text": "A healthy starter doubles in size 4–6 hours after feeding", "timestamp": "3:20", "timestamp_seconds": 200},
            {"text": "Autolyse for 30 minutes to develop gluten without kneading", "timestamp": "11:45", "timestamp_seconds": 705},
            {"text": "Cold proofing overnight (8–16h) in the fridge develops complex flavor", "timestamp": "28:30", "timestamp_seconds": 1710},
            {"text": "Score at 45 degrees to control oven spring direction", "timestamp": "35:00", "timestamp_seconds": 2100},
            {"text": "Bake covered at 500°F for 20 min, then uncovered at 450°F for 25 min", "timestamp": "36:10", "timestamp_seconds": 2170},
        ],
        "quotes": [
            {"text": "Sourdough is 80% patience and 20% technique.", "timestamp": "1:30", "timestamp_seconds": 90},
        ],
        "action_items": [
            {"text": "Create a sourdough starter with 50g flour and 50g water today"},
            {"text": "Feed starter daily for 7 days before attempting first loaf"},
            {"text": "Buy a Dutch oven — it's non-negotiable for proper crust"},
            {"text": "Track hydration percentages for every bake in a notebook"},
        ],
        "tags": ["cooking", "baking", "sourdough", "bread", "fermentation"],
        "duration_seconds": 2580,
    },
    {
        "source_url": "https://www.tiktok.com/@creator/video/7123456789",
        "platform": "tiktok",
        "title": "5 Python Tricks That Will Save You Hours",
        "tldr": "Quick but powerful Python patterns covering list comprehensions, walrus operator, f-string debugging, dataclass magic, and contextlib for cleaner code.",
        "key_points": [
            {"text": "Use := walrus operator to assign and test in one expression", "timestamp": "0:45", "timestamp_seconds": 45},
            {"text": "f-string debugging with = sign: f'{variable=}' prints name and value", "timestamp": "1:30", "timestamp_seconds": 90},
            {"text": "dataclasses.field(default_factory=list) prevents the mutable default trap", "timestamp": "2:15", "timestamp_seconds": 135},
        ],
        "quotes": [],
        "action_items": [
            {"text": "Refactor one existing function using a list comprehension"},
            {"text": "Replace print debugging with f-string = syntax in current project"},
        ],
        "tags": ["python", "programming", "tips", "developer", "coding"],
        "duration_seconds": 178,
    },
    {
        "source_url": "https://www.instagram.com/reel/ABC123/",
        "platform": "instagram",
        "title": "Morning Routine for Peak Productivity",
        "tldr": "A science-backed 90-minute morning routine covering light exposure, exercise timing, and focus blocks that optimizes cortisol and dopamine for all-day performance.",
        "key_points": [
            {"text": "Get sunlight in your eyes within 30 minutes of waking — no sunglasses", "timestamp": "0:30", "timestamp_seconds": 30},
            {"text": "Delay caffeine 90 minutes post-wake to avoid the afternoon crash", "timestamp": "1:15", "timestamp_seconds": 75},
            {"text": "Exercise before your first cognitive task to prime dopamine systems", "timestamp": "2:00", "timestamp_seconds": 120},
            {"text": "First 90 minutes of work should be your hardest cognitive task", "timestamp": "2:45", "timestamp_seconds": 165},
        ],
        "quotes": [
            {"text": "Your first hour sets the tone for your nervous system all day.", "timestamp": "0:15", "timestamp_seconds": 15},
        ],
        "action_items": [
            {"text": "Step outside within 5 minutes of waking tomorrow — even if cloudy"},
            {"text": "Move your first coffee to 9:30am for one week and track energy"},
            {"text": "Block 9–10:30am as deep work time in your calendar starting Monday"},
        ],
        "tags": ["productivity", "morning-routine", "health", "focus", "habits"],
        "duration_seconds": 210,
    },
    {
        "source_url": "https://www.youtube.com/watch?v=def456",
        "platform": "youtube",
        "title": "How Compound Interest Actually Works",
        "tldr": "A visual explanation of compound interest using real numbers, debunking common misconceptions about when compounding actually matters and the rule of 72.",
        "key_points": [
            {"text": "The rule of 72: divide 72 by your interest rate to find years to double", "timestamp": "4:20", "timestamp_seconds": 260},
            {"text": "Compounding frequency matters far less than rate and time horizon", "timestamp": "9:15", "timestamp_seconds": 555},
            {"text": "Starting 10 years earlier is worth more than doubling your contribution amount", "timestamp": "14:00", "timestamp_seconds": 840},
        ],
        "quotes": [
            {"text": "Time in the market beats timing the market every single decade.", "timestamp": "18:30", "timestamp_seconds": 1110},
        ],
        "action_items": [
            {"text": "Calculate your own rule-of-72 number with your current investment rate"},
            {"text": "Open a Roth IRA this week if you don't have one — even fund it with $1"},
            {"text": "Set up automatic monthly investment contributions, however small"},
        ],
        "tags": ["finance", "investing", "compound-interest", "money", "personal-finance"],
        "duration_seconds": 1380,
    },
]


async def reset_collection(db, name: str) -> None:
    try:
        await db[name].drop()
        print(f"  Dropped collection: {name}")
    except Exception:
        pass


async def main(do_reset: bool = False) -> None:
    from app.config import settings
    from app.database import connect_db, _client
    from app.models.note import (
        NoteDocument, Platform, NoteStatus, KeyPoint, Quote, ActionItem, RawMetadata
    )
    from app.models.collection import CollectionDocument
    from app.models.user import UserDocument
    from app.models.job import JobDocument

    if settings.is_production:
        print("ERROR: Seed script must not run in production.")
        sys.exit(1)

    await connect_db()
    db = _client[settings.mongodb_db_name]  # type: ignore[index]
    print(f"Connected: {settings.mongodb_db_name}\n")

    if do_reset:
        print("Resetting collections...")
        for col in ["notes", "collections", "users", "jobs"]:
            await reset_collection(db, col)
        print()

    # ── Seed user ─────────────────────────────────────────────────────────────
    existing = await UserDocument.find_one(UserDocument.clerk_id == SEED_CLERK_ID)
    if existing:
        user = existing
        print(f"User exists: {user.email}")
    else:
        user = UserDocument(
            clerk_id=SEED_CLERK_ID,
            email=SEED_EMAIL,
            first_name="Dev",
            last_name="Seed",
        )
        await user.insert()
        print(f"Created user: {user.email}")

    # ── Seed notes ────────────────────────────────────────────────────────────
    print(f"\nSeeding {len(SAMPLE_NOTES)} notes...")
    created_notes = []
    now = datetime.now(timezone.utc)

    for i, data in enumerate(SAMPLE_NOTES):
        # stagger created_at so library sorting looks realistic
        created_at = now - timedelta(days=len(SAMPLE_NOTES) - i, hours=random.randint(0, 8))

        note = NoteDocument(
            owner_id=user.clerk_id,
            source_url=data["source_url"],
            platform=Platform(data["platform"]),
            title=data["title"],
            tldr=data["tldr"],
            key_points=[KeyPoint(**kp) for kp in data["key_points"]],
            quotes=[Quote(**q) for q in data.get("quotes", [])],
            action_items=[ActionItem(**ai) for ai in data["action_items"]],
            tags=data["tags"],
            duration_seconds=data.get("duration_seconds"),
            status=NoteStatus.complete,
            # Stub embeddings so semantic search doesn't crash
            embeddings=[round(random.uniform(-0.1, 0.1), 6) for _ in range(1536)],
            raw_metadata=RawMetadata(
                original_title=data["title"],
                caption_source="whisper",
            ),
            created_at=created_at,
            processed_at=created_at + timedelta(seconds=random.randint(20, 55)),
        )
        await note.insert()
        created_notes.append(note)
        print(f"  [{i+1}/{len(SAMPLE_NOTES)}] {note.title[:50]}")

    # ── Seed collections ──────────────────────────────────────────────────────
    print("\nSeeding collections...")

    business_notes = [n for n in created_notes if any(t in n.tags for t in ["saas", "finance", "entrepreneurship"])]
    learning_notes = [n for n in created_notes if any(t in n.tags for t in ["python", "programming"])]

    business = CollectionDocument(
        owner_id=user.clerk_id,
        name="Business & Finance",
        description="Notes on building products and managing money",
        emoji="💼",
        note_ids=[str(n.id) for n in business_notes],
    )
    await business.insert()
    print(f"  Collection: {business.name} ({business.note_count()} notes)")

    dev = CollectionDocument(
        owner_id=user.clerk_id,
        name="Developer Skills",
        description="Programming tips and technical deep-dives",
        emoji="💻",
        note_ids=[str(n.id) for n in learning_notes],
    )
    await dev.insert()
    print(f"  Collection: {dev.name} ({dev.note_count()} notes)")

    # ── Summary ────────────────────────────────────────────────────────────────
    print(f"""
Seed complete!
  User:        {user.email} (clerk_id: {user.clerk_id})
  Notes:       {len(created_notes)}
  Collections: 2

Use this clerk_id to test authenticated API calls:
  {SEED_CLERK_ID}
""")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="Drop collections before seeding")
    args = parser.parse_args()
    asyncio.run(main(do_reset=args.reset))
