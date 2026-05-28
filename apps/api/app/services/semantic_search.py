"""
Semantic search service.
Uses MongoDB Atlas Vector Search ($vectorSearch) to find notes by embedding
similarity — enabling conceptual queries ("pricing strategy") to match
notes that don't contain those exact words.
"""
from __future__ import annotations

from typing import Any

import structlog
from beanie import PydanticObjectId
from motor.motor_asyncio import AsyncIOMotorCollection

from app.models.note import NoteDocument

logger = structlog.get_logger(__name__)

# Minimum cosine similarity score to include in results
MIN_SIMILARITY_SCORE = 0.72

# Atlas Vector Search index name (created manually in Atlas UI)
VECTOR_INDEX_NAME = "note_embeddings_index"


async def search_notes_by_embedding(
    owner_id: str,
    query_vector: list[float],
    top_k: int = 10,
    exclude_note_id: str | None = None,
) -> list[dict[str, Any]]:
    """
    Perform an Atlas Vector Search for notes semantically similar to query_vector.
    Returns list of dicts with note fields + similarity score.

    Pre-filtered by owner_id so users only see their own notes.
    Requires Atlas M10+ cluster with vector index configured.
    """
    collection: AsyncIOMotorCollection = NoteDocument.get_motor_collection()  # type: ignore

    # Build pre-filter — always scope to owner
    pre_filter: dict[str, Any] = {"owner_id": {"$eq": owner_id}}
    if exclude_note_id:
        try:
            pre_filter["_id"] = {"$ne": PydanticObjectId(exclude_note_id)}
        except Exception:
            pass

    pipeline = [
        {
            "$vectorSearch": {
                "index": VECTOR_INDEX_NAME,
                "path": "embeddings",
                "queryVector": query_vector,
                "numCandidates": top_k * 10,  # over-fetch for pre-filter
                "limit": top_k,
                "filter": pre_filter,
            }
        },
        {
            "$project": {
                "_id": 1,
                "title": 1,
                "tldr": 1,
                "platform": 1,
                "thumbnail_url": 1,
                "tags": 1,
                "source_url": 1,
                "created_at": 1,
                "score": {"$meta": "vectorSearchScore"},
            }
        },
        {
            "$match": {"score": {"$gte": MIN_SIMILARITY_SCORE}}
        },
    ]

    try:
        cursor = collection.aggregate(pipeline)
        results = await cursor.to_list(length=top_k)
        logger.info(
            "vector_search_done",
            owner_id=owner_id,
            results=len(results),
            top_score=round(results[0]["score"], 3) if results else 0,
        )
        return results
    except Exception as e:
        error_str = str(e)
        if "vectorSearch" in error_str or "index" in error_str.lower():
            logger.warning(
                "vector_search_unavailable",
                error=error_str[:200],
                hint="Atlas Vector Search index may not be configured. See docs/atlas-vector-search-setup.md",
            )
        else:
            logger.error("vector_search_failed", error=error_str)
        return []


async def find_related_notes(
    note: NoteDocument,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """
    Find notes related to the given note using its stored embedding.
    Excludes the note itself from results.
    """
    if not note.embeddings:
        return []

    return await search_notes_by_embedding(
        owner_id=note.owner_id,
        query_vector=note.embeddings,
        top_k=top_k,
        exclude_note_id=str(note.id),
    )
