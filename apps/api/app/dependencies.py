"""
FastAPI shared dependencies.
All protected routes inject get_current_user to get the UserDocument.
"""
from fastapi import Depends, HTTPException, status

from app.auth import get_clerk_user_id
from app.models.user import UserDocument


async def get_current_user(
    clerk_id: str = Depends(get_clerk_user_id),
) -> UserDocument:
    """
    Resolves Clerk user ID → UserDocument from MongoDB.
    Creates the user record if this is their first authenticated request
    (Clerk webhook may not have fired yet in development).
    """
    user = await UserDocument.find_one(UserDocument.clerk_id == clerk_id)

    if user is None:
        # Fallback: lazily create user if webhook hasn't synced yet
        # This should be rare in production; Clerk webhook handles creation.
        user = UserDocument(clerk_id=clerk_id)
        await user.insert()

    return user


async def get_current_pro_user(
    user: UserDocument = Depends(get_current_user),
) -> UserDocument:
    """Dependency that requires the user to have a Pro subscription."""
    if user.tier != "pro":
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="This feature requires a Pro subscription",
        )
    return user


async def check_body_size(request: Request) -> None:
    """
    Dependency: reject requests with Content-Length > 10 MB.
    Prevents memory exhaustion from large payloads.
    Add as a dependency on any POST/PATCH endpoint that accepts a body.
    Already enforced globally via the import-endpoint body validator.
    """
    from fastapi import Request as _Req
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > 10 * 1024 * 1024:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=413,
            detail="Request body too large. Maximum size is 10 MB.",
        )
