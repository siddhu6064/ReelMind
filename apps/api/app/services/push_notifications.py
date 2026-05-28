"""
Expo Push Notification service.
Sends "Your note is ready" notifications to mobile devices via Expo's
push notification infrastructure when a note finishes processing.

Docs: https://docs.expo.dev/push-notifications/sending-notifications/
"""
from __future__ import annotations

import asyncio
from typing import Any

import httpx
import structlog

from app.models.user import UserDocument

logger = structlog.get_logger(__name__)

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"
EXPO_PUSH_RECEIPT_URL = "https://exp.host/--/api/v2/push/getReceipts"

# Expo push tickets tell us whether the message was queued.
# We process receipts to detect invalid tokens and remove them.
MAX_TOKENS_PER_REQUEST = 100


class PushNotificationService:

    async def send_note_ready(
        self,
        owner_id: str,
        note_id: str,
        note_title: str,
    ) -> None:
        """
        Send a "note is ready" push notification to all of the user's
        registered devices.

        Silently no-ops if the user has no push tokens or the request fails —
        push notifications are best-effort and must never crash the worker.
        """
        user = await UserDocument.find_one(UserDocument.clerk_id == owner_id)
        if not user or not user.expo_push_tokens:
            return

        messages = [
            {
                "to": token,
                "title": "Note ready! 📝",
                "body": note_title[:80] if note_title else "Your note has been generated",
                "data": {"note_id": note_id, "type": "note_ready"},
                "sound": "default",
                "badge": 1,
                "channelId": "note-ready",
                "_displayInForeground": True,
            }
            for token in user.expo_push_tokens
            if token.startswith("ExponentPushToken[")
        ]

        if not messages:
            return

        try:
            tickets = await self._send_batch(messages)
            await self._process_tickets(owner_id, user, tickets)
        except Exception as e:
            logger.error(
                "push_notification_failed",
                owner_id=owner_id,
                note_id=note_id,
                error=str(e),
            )

    async def _send_batch(self, messages: list[dict]) -> list[dict]:
        """
        Send push messages to Expo in batches of up to 100.
        Returns list of push tickets.
        """
        all_tickets: list[dict] = []

        async with httpx.AsyncClient(timeout=15) as client:
            for i in range(0, len(messages), MAX_TOKENS_PER_REQUEST):
                batch = messages[i : i + MAX_TOKENS_PER_REQUEST]
                resp = await client.post(
                    EXPO_PUSH_URL,
                    json=batch,
                    headers={
                        "Accept": "application/json",
                        "Content-Type": "application/json",
                        "Accept-Encoding": "gzip, deflate",
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                tickets = data.get("data", [])
                all_tickets.extend(tickets)

        logger.info(
            "push_notifications_sent",
            count=len(messages),
            tickets=len(all_tickets),
        )
        return all_tickets

    async def _process_tickets(
        self,
        owner_id: str,
        user: UserDocument,
        tickets: list[dict[str, Any]],
    ) -> None:
        """
        Examine push tickets and prune invalid tokens from the user's device list.
        Expo returns status="error" with details.code="DeviceNotRegistered" for
        stale tokens that should be removed.
        """
        invalid_tokens: list[str] = []

        for i, ticket in enumerate(tickets):
            if ticket.get("status") == "error":
                details = ticket.get("details", {})
                if details.get("error") == "DeviceNotRegistered":
                    # This token is no longer valid — remove it
                    if i < len(user.expo_push_tokens):
                        invalid_tokens.append(user.expo_push_tokens[i])

        if invalid_tokens:
            user.expo_push_tokens = [
                t for t in user.expo_push_tokens if t not in invalid_tokens
            ]
            await user.save()
            logger.info(
                "push_tokens_pruned",
                owner_id=owner_id,
                removed=len(invalid_tokens),
            )


# Module-level singleton
_service: PushNotificationService | None = None


def get_push_service() -> PushNotificationService:
    global _service
    if _service is None:
        _service = PushNotificationService()
    return _service
