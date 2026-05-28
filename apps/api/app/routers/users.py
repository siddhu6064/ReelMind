"""Users router — GET /users/me for Phase 4 Settings page."""
from pydantic import BaseModel
from fastapi import APIRouter, Depends
from app.dependencies import get_current_user
from app.models.user import UserDocument

router = APIRouter()

@router.get("/users/me")
async def get_me(user: UserDocument = Depends(get_current_user)) -> dict:
    return {
        "id": str(user.id),
        "clerk_id": user.clerk_id,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "tier": user.tier,
        "notes_this_month": user.notes_this_month,
        "subscription_ends_at": user.subscription_ends_at.isoformat() if user.subscription_ends_at else None,
    }

@router.patch("/users/me")
async def update_me(
    body: dict,
    user: UserDocument = Depends(get_current_user),
) -> dict:
    from datetime import datetime, timezone
    if "first_name" in body: user.first_name = body["first_name"]
    if "last_name" in body: user.last_name = body["last_name"]
    user.updated_at = datetime.now(timezone.utc)
    await user.save()
    return {"status": "updated"}


class PushTokenBody(BaseModel):
    token: str

@router.post("/users/me/push-token")
async def register_push_token(
    body: PushTokenBody,
    user: UserDocument = Depends(get_current_user),
) -> dict:
    """Register an Expo push token for mobile push notifications."""
    if body.token and body.token.startswith("ExponentPushToken["):
        await user.add_push_token(body.token)
    return {"registered": True}
