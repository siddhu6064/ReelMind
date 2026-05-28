"""
scripts/create_indexes.py

Run after first deploy to verify all Beanie-managed indexes exist.
The Atlas Vector Search index must still be created manually in the UI.

Usage:
    cd apps/api
    source .venv/bin/activate
    python scripts/create_indexes.py
"""
import asyncio
import sys

sys.path.insert(0, ".")  # run from apps/api/


async def main() -> None:
    from app.config import settings
    from app.database import connect_db, _client

    print(f"Connecting to MongoDB ({settings.environment})...")
    await connect_db()
    print(f"Connected to: {settings.mongodb_db_name}\n")

    db = _client[settings.mongodb_db_name]  # type: ignore[index]

    # ── List existing indexes per collection ──────────────────────────────────
    for collection_name in ["notes", "collections", "users", "jobs"]:
        try:
            collection = db[collection_name]
            indexes = await collection.index_information()
            print(f"Collection: {collection_name}")
            for name, info in indexes.items():
                keys = info.get("key", [])
                unique = "UNIQUE" if info.get("unique") else ""
                ttl = f"TTL={info['expireAfterSeconds']}s" if "expireAfterSeconds" in info else ""
                print(f"  [{name}] {keys} {unique} {ttl}".rstrip())
            print()
        except Exception as e:
            print(f"  ERROR reading {collection_name}: {e}\n")

    # ── Check for Vector Search index ────────────────────────────────────────
    print("Checking for Atlas Vector Search index...")
    print("NOTE: Vector Search indexes are NOT visible via list_indexes().")
    print("Verify manually in Atlas UI → Search tab → 'note_embeddings_index'")
    print()

    # ── Remind about TTL index ────────────────────────────────────────────────
    jobs_collection = db["jobs"]
    job_indexes = await jobs_collection.index_information()
    has_ttl = any(
        "expireAfterSeconds" in info for info in job_indexes.values()
    )
    if has_ttl:
        print("TTL index on jobs.completed_at: FOUND")
    else:
        print("TTL index on jobs.completed_at: NOT FOUND")
        print("  → Create in Atlas UI: field=completed_at, expireAfterSeconds=604800")

    print("\nDone.")


if __name__ == "__main__":
    asyncio.run(main())
