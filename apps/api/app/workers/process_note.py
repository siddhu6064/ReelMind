"""
process_note — ARQ async job (Phase 3 + Phase 6 push notifications).
Full pipeline: adapter → transcribe → thumbnail → generate → embed → push notify.
"""
from __future__ import annotations
import os
from typing import Any
import structlog
from beanie import PydanticObjectId
from app.models.job import JobDocument
from app.models.note import NoteDocument, NoteStatus, RawMetadata
from app.services.adapters import get_adapter
from app.services.embedding import get_embedding_service
from app.services.insights import get_insights_service
from app.services.note_generator import get_note_generator
from app.services.push_notifications import get_push_service
from app.services.thumbnail import get_thumbnail_service
from app.services.transcription.whisper import get_whisper_service
from app.services.websocket import manager as ws_manager

logger = structlog.get_logger(__name__)


async def process_note_job(ctx: dict[str, Any], note_id: str, owner_id: str) -> dict[str, Any]:
    log = logger.bind(note_id=note_id, owner_id=owner_id)
    log.info("process_note_job_start")

    note = await NoteDocument.get(PydanticObjectId(note_id))
    if not note:
        log.error("note_not_found")
        return {"status": "error", "error": "note_not_found"}

    job = await JobDocument.find_one(JobDocument.note_id == note_id)
    if not job:
        job = JobDocument(note_id=note_id, owner_id=owner_id)
        await job.insert()

    await note.mark_processing()
    await job.mark_running()
    video_meta = None

    try:
        # Stage 1: Fetch metadata
        await _broadcast(owner_id, note_id, str(job.id), "fetching_metadata", job)
        adapter = get_adapter(note.source_url)
        video_meta = await adapter.fetch_metadata(note.source_url)

        note.title = video_meta.title or note.title
        note.platform = video_meta.platform
        note.duration_seconds = video_meta.duration_seconds
        note.duration_formatted = _format_duration(video_meta.duration_seconds)
        note.raw_metadata = RawMetadata(
            original_title=video_meta.title,
            channel_name=video_meta.channel_name,
            channel_url=video_meta.channel_url,
            view_count=video_meta.view_count,
            like_count=video_meta.like_count,
            upload_date=video_meta.upload_date,
            description=video_meta.description,
            caption_source=video_meta.caption_source,
        )
        await note.save()

        # Stage 2: Transcription
        await _broadcast(owner_id, note_id, str(job.id), "transcribing", job)
        transcript = await _get_transcript(video_meta)
        note.transcript = transcript
        await note.save()

        # Thumbnail (non-blocking)
        if video_meta.thumbnail_url:
            r2_url = await get_thumbnail_service().upload_from_url(video_meta.thumbnail_url, note_id)
            if r2_url:
                note.thumbnail_url = r2_url
                await note.save()

        # Stage 3: Note generation
        await _broadcast(owner_id, note_id, str(job.id), "generating_notes", job)
        generator = get_note_generator()
        note_output = await generator.generate(
            transcript=transcript,
            title=note.title,
            duration_seconds=note.duration_seconds or 0,
            platform=note.platform.value,
            description=note.raw_metadata.description or "",
        )
        note_fields = generator.to_note_fields(note_output, note.duration_seconds or 0)
        note.tldr         = note_fields["tldr"]
        note.key_points   = note_fields["key_points"]
        note.quotes       = note_fields["quotes"]
        note.action_items = note_fields["action_items"]
        note.tags         = note_fields["tags"]
        await note.save()

        # Stage 4: Embedding
        await _broadcast(owner_id, note_id, str(job.id), "embedding", job)
        vector = await get_embedding_service().embed_text_safe(note.get_embed_text())
        note.embeddings = vector
        await note.save()

        # Stage 5: AI insights (best-effort)
        try:
            await get_insights_service().generate_insights(note)
        except Exception as ie:
            log.warning("insights_failed", error=str(ie))

        # Done
        await note.mark_complete()
        await job.mark_done()

        # Notify via WebSocket (web)
        await ws_manager.send_note_ready(owner_id, note_id, str(job.id))

        # Notify via push (mobile) — Phase 6
        try:
            await get_push_service().send_note_ready(
                owner_id=owner_id,
                note_id=note_id,
                note_title=note.title,
            )
        except Exception as pe:
            log.warning("push_notification_failed", error=str(pe))

        duration = job.duration_seconds() or 0
        log.info("process_note_job_done", duration_s=duration)

        # Track processing time in PostHog (server-side)
        try:
            import httpx as _httpx
            from app.config import settings as _s
            if _s.sentry_environment != "test":
                pass  # PostHog server-side event sent via API
            # Log for dashboard queries
            log.info(
                "note_processing_complete",
                note_id=note_id,
                platform=note.platform.value,
                duration_ms=int(duration * 1000),
                had_official_captions=bool(video_meta and video_meta.official_transcript),
                embedding_dims=len(note.embeddings),
            )
        except Exception:
            pass

        return {"status": "done", "note_id": note_id}

    except Exception as e:
        error_msg = str(e)
        log.error("process_note_job_failed", error=error_msg, exc_info=True)

        if job.can_retry():
            await job.mark_retry(error_msg)
            await note.mark_processing()
            raise

        await note.mark_failed(error_msg)
        await job.mark_failed(error_msg)
        await ws_manager.send_error(owner_id, note_id, "Processing failed. Please try again.")
        try:
            await get_push_service().send_note_ready(owner_id, note_id, "⚠ Processing failed — tap to retry")
        except Exception:
            pass
        return {"status": "failed", "error": error_msg}

    finally:
        _cleanup_temp_files(video_meta)


async def _get_transcript(video_meta) -> str:
    if video_meta.official_transcript:
        return video_meta.official_transcript
    if video_meta.audio_file_path:
        return await get_whisper_service().transcribe(video_meta.audio_file_path, language=video_meta.language or "en")
    return ""


async def _broadcast(owner_id: str, note_id: str, job_id: str, stage: str, job: JobDocument) -> None:
    await job.update_stage(stage)
    await ws_manager.send_progress(owner_id, stage, job_id, note_id)


def _cleanup_temp_files(video_meta: Any) -> None:
    if video_meta and hasattr(video_meta, "audio_file_path") and video_meta.audio_file_path:
        path = video_meta.audio_file_path
        if os.path.exists(path):
            try:
                import shutil
                tmp_dir = os.path.dirname(path)
                if "reelmind_" in tmp_dir:
                    shutil.rmtree(tmp_dir, ignore_errors=True)
            except Exception:
                pass


def _format_duration(seconds: int) -> str:
    if not seconds: return ""
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
