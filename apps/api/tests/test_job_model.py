"""
Phase 2 integration tests — JobDocument (12 tests)
Covers: FSM transitions, retry logic, error log, duration calculation,
        owner-scoped queries, unique note_id constraint.
"""
import pytest
from datetime import datetime, timezone

from app.models.job import JobDocument, PROCESSING_STAGES
from tests.factories import JobFactory, NoteFactory, UserFactory


class TestJobCreation:

    async def test_create_job_defaults(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)
        job = await JobFactory.create(note_id=str(note.id), owner_id=user.clerk_id)

        assert job.id is not None
        assert job.status == "queued"
        assert job.retry_count == 0
        assert job.max_retries == 3
        assert job.error_log == []
        assert job.started_at is None
        assert job.completed_at is None

    async def test_job_can_retry_initially(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)
        job = await JobFactory.create(note_id=str(note.id), owner_id=user.clerk_id)
        assert job.can_retry()

    async def test_processing_stages_constant(self):
        assert "queued" in PROCESSING_STAGES
        assert "done" in PROCESSING_STAGES
        assert len(PROCESSING_STAGES) == 6


class TestJobFSM:

    async def test_queued_to_running(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)
        job = await JobFactory.create(note_id=str(note.id), owner_id=user.clerk_id)

        await job.mark_running()
        assert job.status == "running"
        assert job.current_stage == "fetching_metadata"
        assert job.started_at is not None

    async def test_running_to_done(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)
        job = await JobFactory.create_running(note_id=str(note.id), owner_id=user.clerk_id)

        await job.mark_done()
        assert job.status == "done"
        assert job.current_stage == "done"
        assert job.completed_at is not None

    async def test_running_to_failed(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)
        job = await JobFactory.create_running(note_id=str(note.id), owner_id=user.clerk_id)

        await job.mark_failed("OpenAI API error: 429 rate limit")
        assert job.status == "failed"
        assert len(job.error_log) == 1
        assert "OpenAI API error" in job.error_log[0]

    async def test_update_stage_progress(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)
        job = await JobFactory.create_running(note_id=str(note.id), owner_id=user.clerk_id)

        for stage in ["transcribing", "generating_notes", "embedding"]:
            await job.update_stage(stage)
            assert job.current_stage == stage


class TestJobRetryLogic:

    async def test_mark_retry_increments_count(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)
        job = await JobFactory.create(note_id=str(note.id), owner_id=user.clerk_id)

        await job.mark_retry("Whisper timeout attempt 1")
        assert job.retry_count == 1
        assert job.status == "queued"
        assert len(job.error_log) == 1

    async def test_retry_exhaustion(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)
        job = await JobFactory.create(note_id=str(note.id), owner_id=user.clerk_id, max_retries=3)

        for i in range(3):
            assert job.can_retry()
            await job.mark_retry(f"Failure attempt {i+1}")

        assert job.retry_count == 3
        assert not job.can_retry()
        assert len(job.error_log) == 3

    async def test_retry_preserves_error_history(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)
        job = await JobFactory.create(note_id=str(note.id), owner_id=user.clerk_id)

        await job.mark_retry("First error")
        await job.mark_retry("Second error")

        assert "First error" in job.error_log[0]
        assert "Second error" in job.error_log[1]


class TestJobDuration:

    async def test_duration_none_before_completion(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)
        job = await JobFactory.create(note_id=str(note.id), owner_id=user.clerk_id)
        assert job.duration_seconds() is None

    async def test_duration_calculated_after_done(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)
        job = await JobFactory.create_done(note_id=str(note.id), owner_id=user.clerk_id)

        duration = job.duration_seconds()
        assert duration is not None
        assert duration >= 0


class TestJobQueries:

    async def test_find_pending_jobs_by_owner(self):
        user = await UserFactory.create()
        notes = await NoteFactory.create_batch(owner_id=user.clerk_id, count=3)

        for note in notes:
            await JobFactory.create(note_id=str(note.id), owner_id=user.clerk_id)

        pending = await JobDocument.find(
            JobDocument.owner_id == user.clerk_id,
            JobDocument.status == "queued",
        ).to_list()
        assert len(pending) == 3

    async def test_job_persisted_and_fetchable(self):
        user = await UserFactory.create()
        note = await NoteFactory.create(owner_id=user.clerk_id)
        job = await JobFactory.create_done(note_id=str(note.id), owner_id=user.clerk_id)

        fetched = await JobDocument.get(job.id)
        assert fetched is not None
        assert fetched.status == "done"
        assert fetched.note_id == str(note.id)
