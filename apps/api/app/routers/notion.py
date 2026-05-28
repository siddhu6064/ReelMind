"""
Notion router — OAuth connect + note export.

GET  /notion/auth        → redirect to Notion OAuth
GET  /notion/callback    → exchange code → store token → redirect to settings
POST /notion/export/:id  → push note to Notion (Pro only)
DELETE /notion/disconnect → remove Notion connection
"""
from __future__ import annotations
import secrets, structlog
from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from app.dependencies import get_current_user, get_current_pro_user
from app.exceptions import ForbiddenError, NotFoundError
from app.models.note import NoteDocument
from app.models.user import UserDocument
from app.services.notion_export import get_notion_service
from app.utils.crypto import encrypt_token

logger = structlog.get_logger(__name__)
router = APIRouter()
_FRONTEND_SETTINGS = "https://app.reelmind.app/settings"

# In-memory state store (use Redis in production for multi-instance)
_pending_states: dict[str, str] = {}


@router.get("/notion/auth")
async def notion_auth(user: UserDocument = Depends(get_current_pro_user)) -> RedirectResponse:
    state = secrets.token_urlsafe(32)
    _pending_states[state] = user.clerk_id
    url = get_notion_service().build_auth_url(state)
    return RedirectResponse(url=url, status_code=302)


@router.get("/notion/callback")
async def notion_callback(code: str = Query(...), state: str = Query(...)) -> RedirectResponse:
    clerk_id = _pending_states.pop(state, None)
    if not clerk_id:
        return RedirectResponse(url=f"{_FRONTEND_SETTINGS}?notion=error", status_code=302)

    user = await UserDocument.find_one(UserDocument.clerk_id == clerk_id)
    if not user:
        return RedirectResponse(url=f"{_FRONTEND_SETTINGS}?notion=error", status_code=302)

    try:
        notion_conn = await get_notion_service().exchange_code(code)
        notion_conn.access_token = encrypt_token(notion_conn.access_token)
        user.notion = notion_conn
        await user.save()
        logger.info("notion_connected", clerk_id=clerk_id, workspace=notion_conn.workspace_name)
    except Exception as e:
        logger.error("notion_oauth_failed", error=str(e))
        return RedirectResponse(url=f"{_FRONTEND_SETTINGS}?notion=error", status_code=302)

    return RedirectResponse(url=f"{_FRONTEND_SETTINGS}?notion=connected", status_code=302)


class ExportRequest(BaseModel):
    parent_page_id: str | None = None

@router.post("/notion/export/{note_id}")
async def export_to_notion(
    note_id: str,
    body: ExportRequest = ExportRequest(),
    user: UserDocument = Depends(get_current_pro_user),
) -> dict:
    try:
        note = await NoteDocument.get(PydanticObjectId(note_id))
    except Exception:
        raise NotFoundError("Note", note_id)
    if note is None: raise NotFoundError("Note", note_id)
    if note.owner_id != user.clerk_id: raise ForbiddenError()

    if not user.notion or not user.notion.access_token:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No Notion workspace connected. Visit /settings to connect.")

    try:
        page_url = await get_notion_service().export_note(note=note, user=user, parent_page_id=body.parent_page_id)
        return {"success": True, "notion_url": page_url, "note_id": note_id}
    except Exception as e:
        logger.error("notion_export_failed", note_id=note_id, error=str(e))
        raise HTTPException(status_code=500, detail=f"Notion export failed: {e}")


@router.delete("/notion/disconnect")
async def disconnect_notion(user: UserDocument = Depends(get_current_user)) -> dict:
    user.notion = None
    await user.save()
    return {"disconnected": True}
