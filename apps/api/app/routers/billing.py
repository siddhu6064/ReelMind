"""
Billing router — Stripe + Clerk webhooks.

GET  /billing/checkout → Stripe Checkout redirect
GET  /billing/portal   → Stripe Customer Portal redirect
POST /billing/webhook  → Stripe webhook (signature verified)
POST /billing/clerk    → Clerk webhook: user.created → sync UserDocument
"""
from __future__ import annotations
import hashlib, hmac, json
import structlog
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from app.config import settings
from app.dependencies import get_current_user
from app.models.user import UserDocument
from app.services.stripe_billing import get_billing_service

logger = structlog.get_logger(__name__)
router = APIRouter()

_FRONTEND_URL = "https://app.reelmind.app"
_SUCCESS_URL  = f"{_FRONTEND_URL}/settings?upgrade=success"
_CANCEL_URL   = f"{_FRONTEND_URL}/settings"


@router.get("/billing/checkout")
async def create_checkout(user: UserDocument = Depends(get_current_user)) -> RedirectResponse:
    if user.is_pro():
        return RedirectResponse(url=f"{_FRONTEND_URL}/settings", status_code=302)
    billing = get_billing_service()
    url = await billing.create_checkout_session(user=user, success_url=_SUCCESS_URL, cancel_url=_CANCEL_URL)
    if not url:
        raise HTTPException(status_code=500, detail="Failed to create checkout session")
    return RedirectResponse(url=url, status_code=302)


@router.get("/billing/portal")
async def create_portal(user: UserDocument = Depends(get_current_user)) -> RedirectResponse:
    if not user.is_pro() or not user.stripe_customer_id:
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail="Active Pro subscription required")
    billing = get_billing_service()
    url = await billing.create_portal_session(user)
    return RedirectResponse(url=url, status_code=302)


@router.post("/billing/webhook", status_code=200)
async def stripe_webhook(request: Request, stripe_signature: str = Header(alias="stripe-signature")) -> dict:
    payload = await request.body()
    billing = get_billing_service()
    try:
        return await billing.handle_webhook(payload, stripe_signature)
    except ValueError as e:
        logger.warning("stripe_webhook_rejected", error=str(e))
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/billing/clerk", status_code=200)
async def clerk_webhook(request: Request) -> dict:
    payload = await request.body()
    svix_id        = request.headers.get("svix-id", "")
    svix_timestamp = request.headers.get("svix-timestamp", "")
    svix_signature = request.headers.get("svix-signature", "")

    if not _verify_clerk_sig(svix_id, svix_timestamp, svix_signature, payload):
        raise HTTPException(status_code=400, detail="Invalid webhook signature")

    data = json.loads(payload)
    event_type = data.get("type")

    if event_type == "user.created":
        await _handle_user_created(data.get("data", {}))
    elif event_type == "user.deleted":
        await _handle_user_deleted(data.get("data", {}))

    return {"received": True}


def _verify_clerk_sig(svix_id: str, svix_ts: str, svix_sig: str, payload: bytes) -> bool:
    if not settings.clerk_webhook_secret:
        return True
    secret = settings.clerk_webhook_secret
    import base64
    raw_secret = base64.b64decode(secret[6:]) if secret.startswith("whsec_") else secret.encode()
    signed = f"{svix_id}.{svix_ts}.".encode() + payload
    expected = base64.b64encode(hmac.new(raw_secret, signed, hashlib.sha256).digest()).decode()  # type: ignore
    for sig in svix_sig.split(" "):
        if "," in sig and hmac.compare_digest(expected, sig.split(",", 1)[1]):
            return True
    return False


async def _handle_user_created(user_data: dict) -> None:
    clerk_id = user_data.get("id", "")
    if not clerk_id:
        return
    if await UserDocument.find_one(UserDocument.clerk_id == clerk_id):
        return
    emails = user_data.get("email_addresses", [])
    pid = user_data.get("primary_email_address_id")
    email = next((e.get("email_address","") for e in emails if e.get("id") == pid), "")
    user = UserDocument(clerk_id=clerk_id, email=email,
                        first_name=user_data.get("first_name",""), last_name=user_data.get("last_name",""),
                        avatar_url=user_data.get("image_url"))
    await user.insert()
    logger.info("clerk_user_created", clerk_id=clerk_id)


async def _handle_user_deleted(user_data: dict) -> None:
    clerk_id = user_data.get("id", "")
    if not clerk_id: return
    from app.models.note import NoteDocument
    from app.models.collection import CollectionDocument
    from app.models.job import JobDocument
    await NoteDocument.find(NoteDocument.owner_id == clerk_id).delete()
    await CollectionDocument.find(CollectionDocument.owner_id == clerk_id).delete()
    await JobDocument.find(JobDocument.owner_id == clerk_id).delete()
    user = await UserDocument.find_one(UserDocument.clerk_id == clerk_id)
    if user: await user.delete()
    logger.info("clerk_user_deleted", clerk_id=clerk_id)
