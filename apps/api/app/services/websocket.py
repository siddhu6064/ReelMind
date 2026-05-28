"""
WebSocket connection manager.
Tracks active connections per user and broadcasts progress events to clients.

Progress event schema:
  { "type": "progress", "stage": string, "job_id": string, "note_id": string }
  { "type": "note_ready", "note_id": string }
  { "type": "error", "message": string, "note_id": string }
"""
from __future__ import annotations

import json
from collections import defaultdict

import structlog
from fastapi import WebSocket

logger = structlog.get_logger(__name__)


class ConnectionManager:
    """
    Manages active WebSocket connections, keyed by owner_id (Clerk user ID).
    One user can have multiple open connections (multiple tabs/devices).
    """

    def __init__(self) -> None:
        # owner_id → set of active WebSocket connections
        self._connections: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, websocket: WebSocket, owner_id: str) -> None:
        await websocket.accept()
        self._connections[owner_id].add(websocket)
        logger.info("ws_connected", owner_id=owner_id, total=len(self._connections[owner_id]))

    def disconnect(self, websocket: WebSocket, owner_id: str) -> None:
        self._connections[owner_id].discard(websocket)
        if not self._connections[owner_id]:
            del self._connections[owner_id]
        logger.info("ws_disconnected", owner_id=owner_id)

    async def send_progress(
        self,
        owner_id: str,
        stage: str,
        job_id: str,
        note_id: str,
    ) -> None:
        """Broadcast a processing progress update to all of a user's connections."""
        await self._broadcast(owner_id, {
            "type": "progress",
            "stage": stage,
            "job_id": job_id,
            "note_id": note_id,
        })

    async def send_note_ready(self, owner_id: str, note_id: str, job_id: str) -> None:
        """Tell clients the note is ready to display."""
        await self._broadcast(owner_id, {
            "type": "note_ready",
            "note_id": note_id,
            "job_id": job_id,
        })

    async def send_error(self, owner_id: str, note_id: str, message: str) -> None:
        """Notify clients of a permanent processing failure."""
        await self._broadcast(owner_id, {
            "type": "error",
            "note_id": note_id,
            "message": message,
        })

    async def _broadcast(self, owner_id: str, payload: dict) -> None:
        message = json.dumps(payload)
        dead: list[WebSocket] = []

        for ws in list(self._connections.get(owner_id, set())):
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)

        # Clean up dead connections
        for ws in dead:
            self._connections[owner_id].discard(ws)

    def active_user_count(self) -> int:
        return len(self._connections)

    def connection_count(self) -> int:
        return sum(len(conns) for conns in self._connections.values())


# Module-level singleton — shared across all request handlers
manager = ConnectionManager()
