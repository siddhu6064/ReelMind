"""Collections router — full implementation in Phase 4 (these are the core CRUD endpoints)."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from beanie import PydanticObjectId
from app.dependencies import get_current_user
from app.exceptions import NotFoundError, ForbiddenError, FreeTierLimitError
from app.models.collection import CollectionDocument, SmartRules
from app.models.user import UserDocument
from app.config import settings

router = APIRouter()

class CollectionCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: str = Field(default="", max_length=500)
    emoji: str | None = Field(default=None, max_length=2)

class CollectionUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    emoji: str | None = None

class NoteAction(BaseModel):
    note_id: str

def _col_dict(col: CollectionDocument) -> dict:
    return {
        "id": str(col.id),
        "owner_id": col.owner_id,
        "name": col.name,
        "description": col.description,
        "note_ids": col.note_ids,
        "cover_image_url": col.cover_image_url,
        "emoji": col.emoji,
        "is_smart_collection": col.is_smart_collection,
        "smart_rules": col.smart_rules.model_dump(),
        "created_at": col.created_at.isoformat(),
        "updated_at": col.updated_at.isoformat(),
    }

@router.get("/collections")
async def list_collections(user: UserDocument = Depends(get_current_user)) -> dict:
    cols = await CollectionDocument.find(
        CollectionDocument.owner_id == user.clerk_id
    ).sort(-CollectionDocument.created_at).to_list()
    return {"collections": [_col_dict(c) for c in cols]}

@router.post("/collections", status_code=201)
async def create_collection(body: CollectionCreate, user: UserDocument = Depends(get_current_user)) -> dict:
    if not user.is_pro():
        count = await CollectionDocument.find(CollectionDocument.owner_id == user.clerk_id).count()
        if count >= settings.free_tier_max_collections:
            raise FreeTierLimitError("collections", settings.free_tier_max_collections)
    col = CollectionDocument(owner_id=user.clerk_id, name=body.name, description=body.description, emoji=body.emoji)
    await col.insert()
    return _col_dict(col)

@router.get("/collections/{col_id}")
async def get_collection(col_id: str, user: UserDocument = Depends(get_current_user)) -> dict:
    col = await _get_owned(col_id, user.clerk_id)
    return _col_dict(col)

@router.patch("/collections/{col_id}")
async def update_collection(col_id: str, body: CollectionUpdate, user: UserDocument = Depends(get_current_user)) -> dict:
    col = await _get_owned(col_id, user.clerk_id)
    if body.name is not None: col.name = body.name
    if body.description is not None: col.description = body.description
    if body.emoji is not None: col.emoji = body.emoji
    col.updated_at = datetime.now(timezone.utc)
    await col.save()
    return _col_dict(col)

@router.delete("/collections/{col_id}", status_code=204)
async def delete_collection(col_id: str, user: UserDocument = Depends(get_current_user)) -> Response:
    col = await _get_owned(col_id, user.clerk_id)
    await col.delete()
    return Response(status_code=204)

@router.post("/collections/{col_id}/notes")
async def add_note(col_id: str, body: NoteAction, user: UserDocument = Depends(get_current_user)) -> dict:
    col = await _get_owned(col_id, user.clerk_id)
    await col.add_note(body.note_id)
    return _col_dict(col)

@router.delete("/collections/{col_id}/notes/{note_id}")
async def remove_note(col_id: str, note_id: str, user: UserDocument = Depends(get_current_user)) -> dict:
    col = await _get_owned(col_id, user.clerk_id)
    await col.remove_note(note_id)
    return _col_dict(col)

async def _get_owned(col_id: str, owner_id: str) -> CollectionDocument:
    try:
        col = await CollectionDocument.get(PydanticObjectId(col_id))
    except Exception:
        raise NotFoundError("Collection", col_id)
    if col is None: raise NotFoundError("Collection", col_id)
    if col.owner_id != owner_id: raise ForbiddenError()
    return col
