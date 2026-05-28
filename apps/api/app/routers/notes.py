"""
Notes router — the primary API surface for ReelMind.

POST   /notes/import              → enqueue a video URL for processing
GET    /notes                     → list user's note library (paginated)
GET    /notes/:id                 → get a single note (all fields)
PATCH  /notes/:id                 → update editable fields (title, tags, user_notes)
DELETE /notes/:id                 → delete note + thumbnail from R2
GET    /notes/search/semantic     → semantic search via Atlas Vector Search
GET    /notes/search/keyword      → fast title + tag keyword search
GET    /notes/:id/related         → related notes via vector similarity
GET    /notes/:id/export/markdown → export note as .md file download
"""
from __future__ import annotations

import re
from typing import Any

import structlog
from arq import create_pool
from arq.connections import RedisSettings
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.config import settings
from app.dependencies import get_current_user
from app.exceptions import ForbiddenError, FreeTierLimitError, InvalidURLError, NotFoundError, UnsupportedPlatformError
from app.models.job import JobDocument
from app.models.note import NoteDocument, NoteStatus, Platform
from app.models.user import UserDocument
from app.services.adapters import detect_platform, is_supported_url
from app.utils.url_security import validate_video_url
from app.services.embedding import get_embedding_service
from app.services.semantic_search import search_notes_by_embedding

logger = structlog.get_logger(__name__)
router = APIRouter()


# ── Request / Response schemas ────────────────────────────────────────────────

class ImportRequest(BaseModel):
    url: str = Field(..., description="YouTube, Instagram, TikTok, Twitter, or Facebook URL")

class ImportResponse(BaseModel):
    note_id: str
    job_id: str
    platform: str
    message: str

class NoteUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=500)
    tldr: str | None = Field(default=None, max_length=600)
    user_notes: str | None = Field(default=None, max_length=10000)
    tags: list[str] | None = None

class NoteListItem(BaseModel):
    id: str
    title: str
    tldr: str
    platform: str
    thumbnail_url: str | None
    tags: list[str]
    status: str
    duration_formatted: str | None
    source_url: str
    created_at: str

    @classmethod
    def from_doc(cls, note: NoteDocument) -> "NoteListItem":
        return cls(
            id=str(note.id),
            title=note.title,
            tldr=note.tldr,
            platform=note.platform.value,
            thumbnail_url=note.thumbnail_url,
            tags=note.tags,
            status=note.status.value,
            duration_formatted=note.duration_formatted,
            source_url=note.source_url,
            created_at=note.created_at.isoformat(),
        )

class NoteListResponse(BaseModel):
    notes: list[NoteListItem]
    total: int
    page: int
    page_size: int


# ── POST /notes/import ────────────────────────────────────────────────────────

@router.post("/notes/import", response_model=ImportResponse, status_code=201)
async def import_note(
    body: ImportRequest,
    user: UserDocument = Depends(get_current_user),
) -> ImportResponse:
    # Validate URL and block SSRF attempts
    url = validate_video_url(body.url.strip())
    if not is_supported_url(url):
        raise UnsupportedPlatformError(url)

    platform = detect_platform(url)

    if not user.can_create_note(settings.free_tier_notes_per_month):
        raise FreeTierLimitError("notes_per_month", settings.free_tier_notes_per_month)

    note = NoteDocument(owner_id=user.clerk_id, source_url=url, platform=platform, status=NoteStatus.pending)
    await note.insert()
    job = JobDocument(note_id=str(note.id), owner_id=user.clerk_id)
    await job.insert()
    await user.increment_note_count()

    redis_pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
    await redis_pool.enqueue_job("process_note_job", note_id=str(note.id), owner_id=user.clerk_id)
    await redis_pool.aclose()

    logger.info("note_import_queued", note_id=str(note.id), platform=platform.value, owner=user.clerk_id)
    return ImportResponse(
        note_id=str(note.id),
        job_id=str(job.id),
        platform=platform.value,
        message="Video queued. Connect to WebSocket for real-time progress.",
    )


# ── GET /notes ────────────────────────────────────────────────────────────────

@router.get("/notes", response_model=NoteListResponse)
async def list_notes(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    platform: str | None = Query(default=None),
    tag: str | None = Query(default=None),
    sort: str = Query(default="newest", pattern="^(newest|oldest|title)$"),
    user: UserDocument = Depends(get_current_user),
) -> NoteListResponse:
    filters: list = [NoteDocument.owner_id == user.clerk_id]
    if platform:
        try:
            filters.append(NoteDocument.platform == Platform(platform))
        except ValueError:
            pass
    if tag:
        filters.append({"tags": tag})

    sort_field = (
        -NoteDocument.created_at if sort == "newest"
        else NoteDocument.created_at if sort == "oldest"
        else NoteDocument.title
    )

    skip = (page - 1) * page_size
    total = await NoteDocument.find(*filters).count()
    notes = await NoteDocument.find(*filters).sort(sort_field).skip(skip).limit(page_size).to_list()
    return NoteListResponse(notes=[NoteListItem.from_doc(n) for n in notes], total=total, page=page, page_size=page_size)


# ── GET /notes/:id ────────────────────────────────────────────────────────────

@router.get("/notes/{note_id}")
async def get_note(note_id: str, user: UserDocument = Depends(get_current_user)) -> dict:
    note = await _get_owned_note(note_id, user.clerk_id)
    return _note_to_dict(note)


# ── PATCH /notes/:id ─────────────────────────────────────────────────────────

@router.patch("/notes/{note_id}")
async def update_note(note_id: str, body: NoteUpdateRequest, user: UserDocument = Depends(get_current_user)) -> dict:
    note = await _get_owned_note(note_id, user.clerk_id)
    from datetime import datetime, timezone
    if body.title is not None:
        note.title = body.title
    if body.tldr is not None:
        note.tldr = body.tldr
    if body.user_notes is not None:
        note.user_notes = body.user_notes
    if body.tags is not None:
        note.tags = [t.lower().strip()[:50] for t in body.tags if t.strip()][:15]
    note.updated_at = datetime.now(timezone.utc)
    await note.save()
    return _note_to_dict(note)


# ── DELETE /notes/:id ─────────────────────────────────────────────────────────

@router.delete("/notes/{note_id}", status_code=204)
async def delete_note(note_id: str, user: UserDocument = Depends(get_current_user)) -> Response:
    note = await _get_owned_note(note_id, user.clerk_id)
    from app.services.thumbnail import get_thumbnail_service
    try:
        await get_thumbnail_service().delete(note_id)
    except Exception as e:
        logger.warning("thumbnail_delete_failed", note_id=note_id, error=str(e))
    await JobDocument.find(JobDocument.note_id == note_id).delete()
    await note.delete()
    return Response(status_code=204)


# ── GET /notes/search/semantic ────────────────────────────────────────────────

@router.get("/notes/search/semantic")
async def semantic_search(
    q: str = Query(..., min_length=3, max_length=500),
    top_k: int = Query(default=10, ge=1, le=50),
    user: UserDocument = Depends(get_current_user),
) -> dict:
    embedding_svc = get_embedding_service()
    query_vector = await embedding_svc.embed_text_safe(q)
    if not query_vector:
        return {"results": [], "query": q, "message": "Embedding unavailable"}
    results = await search_notes_by_embedding(owner_id=user.clerk_id, query_vector=query_vector, top_k=top_k)
    return {
        "results": [{"note_id": str(r["_id"]), "title": r.get("title",""), "tldr": r.get("tldr",""), "platform": r.get("platform",""), "thumbnail_url": r.get("thumbnail_url"), "tags": r.get("tags",[]), "score": round(r.get("score",0), 3)} for r in results],
        "query": q,
        "total": len(results),
    }


# ── GET /notes/search/keyword ─────────────────────────────────────────────────

@router.get("/notes/search/keyword")
async def keyword_search(
    q: str = Query(..., min_length=1, max_length=200),
    user: UserDocument = Depends(get_current_user),
) -> dict:
    notes = await NoteDocument.find(
        NoteDocument.owner_id == user.clerk_id,
        {"$or": [{"title": {"$regex": re.escape(q), "$options": "i"}}, {"tags": {"$regex": re.escape(q), "$options": "i"}}]},
    ).sort(-NoteDocument.created_at).limit(30).to_list()
    return {"results": [NoteListItem.from_doc(n).model_dump() for n in notes], "query": q, "total": len(notes)}


# ── GET /notes/:id/related ────────────────────────────────────────────────────

@router.get("/notes/{note_id}/related")
async def get_related_notes(note_id: str, user: UserDocument = Depends(get_current_user)) -> dict:
    note = await _get_owned_note(note_id, user.clerk_id)
    from app.services.semantic_search import find_related_notes
    related = await find_related_notes(note=note, top_k=5)
    return {"related": [{"note_id": str(r["_id"]), "title": r.get("title",""), "tldr": r.get("tldr",""), "platform": r.get("platform",""), "thumbnail_url": r.get("thumbnail_url"), "score": round(r.get("score",0), 3)} for r in related]}


# ── GET /notes/:id/export/markdown ───────────────────────────────────────────

@router.get("/notes/{note_id}/export/markdown")
async def export_markdown(note_id: str, user: UserDocument = Depends(get_current_user)) -> StreamingResponse:
    note = await _get_owned_note(note_id, user.clerk_id)
    md = _note_to_markdown(note)
    filename = re.sub(r"[^a-zA-Z0-9_-]", "_", note.title[:50]) or "reelmind_note"
    return StreamingResponse(iter([md]), media_type="text/markdown", headers={"Content-Disposition": f'attachment; filename="{filename}.md"'})


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _get_owned_note(note_id: str, owner_id: str) -> NoteDocument:
    try:
        from beanie import PydanticObjectId
        note = await NoteDocument.get(PydanticObjectId(note_id))
    except Exception:
        raise NotFoundError("Note", note_id)
    if note is None:
        raise NotFoundError("Note", note_id)
    if note.owner_id != owner_id:
        raise ForbiddenError("You do not have access to this note")
    return note


def _note_to_dict(note: NoteDocument) -> dict:
    return {
        "id": str(note.id),
        "owner_id": note.owner_id,
        "source_url": note.source_url,
        "platform": note.platform.value,
        "title": note.title,
        "thumbnail_url": note.thumbnail_url,
        "duration_seconds": note.duration_seconds,
        "duration_formatted": note.duration_formatted,
        "status": note.status.value,
        "tldr": note.tldr,
        "key_points": [kp.model_dump() for kp in note.key_points],
        "quotes": [q.model_dump() for q in note.quotes],
        "action_items": [ai.model_dump() for ai in note.action_items],
        "tags": note.tags,
        "user_notes": note.user_notes,
        "raw_metadata": note.raw_metadata.model_dump(),
        "has_embeddings": bool(note.embeddings),
        "created_at": note.created_at.isoformat(),
        "updated_at": note.updated_at.isoformat(),
        "processed_at": note.processed_at.isoformat() if note.processed_at else None,
    }


def _note_to_markdown(note: NoteDocument) -> str:
    lines = [f"# {note.title}", "", f"> **Source:** [{note.platform.value.title()}]({note.source_url})", f"> **Duration:** {note.duration_formatted or 'unknown'}", f"> **Saved:** {note.created_at.strftime('%B %d, %Y')}", "", "## TL;DR", "", note.tldr, ""]
    if note.key_points:
        lines += ["## Key Points", ""]
        for kp in note.key_points:
            lines.append(f"- **[{kp.timestamp}]** {kp.text}")
        lines.append("")
    if note.action_items:
        lines += ["## Action Items", ""]
        for ai in note.action_items:
            lines.append(f"- [{'x' if ai.completed else ' '}] {ai.text}")
        lines.append("")
    if note.quotes:
        lines += ["## Notable Quotes", ""]
        for q in note.quotes:
            ts = f" *[{q.timestamp}]*" if q.timestamp else ""
            speaker = f" — **{q.speaker}**" if q.speaker else ""
            lines += [f"> \u201c{q.text}\u201d{speaker}{ts}", ""]
    if note.tags:
        lines += ["## Tags", "", " ".join(f"`{t}`" for t in note.tags), ""]
    if note.user_notes:
        lines += ["## My Notes", "", note.user_notes, ""]
    lines += ["---", f"*Generated by ReelMind \u00b7 [View in app](https://app.reelmind.app/notes/{note.id})*"]
    return "\n".join(lines)
