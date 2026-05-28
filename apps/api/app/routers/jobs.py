"""
Jobs router.
GET /jobs/:id   → HTTP polling fallback for job status
WS  /ws/{owner} → WebSocket for real-time progress events
"""
from __future__ import annotations
import structlog
from beanie import PydanticObjectId
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from app.auth import verify_jwt
from app.exceptions import NotFoundError
from app.models.job import JobDocument
from app.services.websocket import manager

logger = structlog.get_logger(__name__)
router = APIRouter()

class JobStatusResponse(BaseModel):
    job_id: str
    note_id: str
    status: str
    current_stage: str
    retry_count: int
    error_log: list[str]
    queued_at: str
    started_at: str | None
    completed_at: str | None
    duration_seconds: float | None

@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str) -> JobStatusResponse:
    try:
        job = await JobDocument.get(PydanticObjectId(job_id))
    except Exception:
        raise NotFoundError("Job", job_id)
    if job is None:
        raise NotFoundError("Job", job_id)
    return JobStatusResponse(
        job_id=str(job.id), note_id=job.note_id, status=job.status,
        current_stage=job.current_stage, retry_count=job.retry_count,
        error_log=job.error_log, queued_at=job.queued_at.isoformat(),
        started_at=job.started_at.isoformat() if job.started_at else None,
        completed_at=job.completed_at.isoformat() if job.completed_at else None,
        duration_seconds=job.duration_seconds(),
    )

@router.websocket("/ws/{owner_id}")
async def websocket_endpoint(websocket: WebSocket, owner_id: str) -> None:
    """
    WebSocket for real-time note processing progress.
    Client sends Bearer token as first message after connecting.
    Server pushes: progress | note_ready | error events.
    """
    await manager.connect(websocket, owner_id)
    logger.info("ws_client_connected", owner_id=owner_id)
    try:
        auth_msg = await websocket.receive_text()
        token = auth_msg.removeprefix("Bearer ").strip()
        try:
            payload = verify_jwt(token)
            token_owner = payload.get("sub", "")
        except Exception:
            await websocket.send_json({"type": "error", "message": "Invalid auth token"})
            await websocket.close(code=4001)
            return
        if token_owner != owner_id:
            await websocket.send_json({"type": "error", "message": "Token owner mismatch"})
            await websocket.close(code=4003)
            return
        await websocket.send_json({"type": "connected", "owner_id": owner_id})
        while True:
            try:
                msg = await websocket.receive_text()
                if msg == "ping":
                    await websocket.send_json({"type": "pong"})
            except WebSocketDisconnect:
                break
    except WebSocketDisconnect:
        logger.info("ws_client_disconnected", owner_id=owner_id)
    except Exception as e:
        logger.error("ws_error", owner_id=owner_id, error=str(e))
    finally:
        manager.disconnect(websocket, owner_id)
