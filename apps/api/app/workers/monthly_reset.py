"""
Monthly usage reset cron job.
Runs on the 1st of each month at midnight UTC.
Resets notes_this_month to 0 for all free-tier users.
"""
from __future__ import annotations

from datetime import datetime, timezone

import structlog
from motor.motor_asyncio import AsyncIOMotorCollection

from app.models.user import UserDocument

logger = structlog.get_logger(__name__)


async def reset_monthly_usage(ctx: dict) -> dict:  # type: ignore[type-arg]
    """
    ARQ cron task: reset notes_this_month for all free-tier users.
    Also resets Pro users (counter is informational for them).
    """
    now = datetime.now(timezone.utc)
    logger.info("monthly_reset_start", ts=now.isoformat())

    collection: AsyncIOMotorCollection = UserDocument.get_motor_collection()  # type: ignore

    result = await collection.update_many(
        {},
        {
            "$set": {
                "notes_this_month": 0,
                "usage_reset_at": now,
                "updated_at": now,
            }
        },
    )

    logger.info(
        "monthly_reset_done",
        users_reset=result.modified_count,
        ts=now.isoformat(),
    )
    return {"users_reset": result.modified_count}
