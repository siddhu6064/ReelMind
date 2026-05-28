"""
Chat router — per-note and library-wide AI chat with SSE streaming.

POST /chat/note/:id   → stream AI response about a single note
POST /chat/library    → stream AI response across whole library (Pro only)
"""
from __future__ import annotations
import json
import structlog
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from app.dependencies import get_current_user, get_current_pro_user
from app.exceptions import NotFoundError, ForbiddenError
from app.models.note import NoteDocument
from app.models.user import UserDocument
from app.services.chat import get_chat_service

logger = structlog.get_logger(__name__)
router = APIRouter()

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    history: list[dict] = Field(default_factory=list, description="Prior [role, content] pairs")

async def _sse_stream(generator):
    """Wrap an async generator as SSE (text/event-stream)."""
    async for chunk in generator:
        data = json.dumps({"token": chunk})
        yield f"data: {data}\n\n"
    yield "data: [DONE]\n\n"

@router.post("/chat/note/{note_id}")
async def chat_about_note(
    note_id: str,
    body: ChatRequest,
    user: UserDocument = Depends(get_current_user),
) -> StreamingResponse:
    """Stream a GPT-4o response about a specific note."""
    try:
        from beanie import PydanticObjectId
        note = await NoteDocument.get(PydanticObjectId(note_id))
    except Exception:
        raise NotFoundError("Note", note_id)
    if note is None:
        raise NotFoundError("Note", note_id)
    if note.owner_id != user.clerk_id:
        raise ForbiddenError()

    chat_svc = get_chat_service()
    stream = chat_svc.stream_note_chat(note=note, user_message=body.message, chat_history=body.history or None)
    return StreamingResponse(_sse_stream(stream), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

@router.post("/chat/library")
async def chat_library(
    body: ChatRequest,
    user: UserDocument = Depends(get_current_pro_user),
) -> StreamingResponse:
    """Stream a GPT-4o response using the user's entire note library as context (Pro only)."""
    chat_svc = get_chat_service()
    stream = chat_svc.stream_library_chat(owner_id=user.clerk_id, user_message=body.message, chat_history=body.history or None)
    return StreamingResponse(_sse_stream(stream), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
