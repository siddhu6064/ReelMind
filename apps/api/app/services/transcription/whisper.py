"""
Whisper transcription service.
Sends audio to OpenAI Whisper API.
For videos > 20 min, splits into chunks to stay under the 25 MB file limit.
"""
from __future__ import annotations

import asyncio
import math
import os
import subprocess
import tempfile

import structlog
from openai import AsyncOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import settings

logger = structlog.get_logger(__name__)

# Whisper file size limit: 25 MB
WHISPER_MAX_BYTES = 24 * 1024 * 1024   # 24 MB (leave 1 MB headroom)
CHUNK_DURATION_SECONDS = 20 * 60        # 20-minute chunks


class WhisperTranscriptionService:
    """
    Transcribes audio files using OpenAI Whisper API.

    For files under 25 MB: sends directly.
    For larger files: splits into 20-minute chunks, transcribes in parallel,
    then joins the results in order.
    """

    def __init__(self) -> None:
        self._client = AsyncOpenAI(api_key=settings.openai_api_key)

    async def transcribe(self, audio_path: str, language: str = "en") -> str:
        """
        Transcribe an audio file. Returns plain text transcript.
        Raises RuntimeError on persistent failure.
        """
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        file_size = os.path.getsize(audio_path)
        logger.info(
            "whisper_transcribe_start",
            path=audio_path,
            size_mb=round(file_size / 1024 / 1024, 2),
        )

        if file_size <= WHISPER_MAX_BYTES:
            return await self._transcribe_file(audio_path, language)
        else:
            return await self._transcribe_chunked(audio_path, language)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=2, min=4, max=30),
        reraise=True,
    )
    async def _transcribe_file(self, audio_path: str, language: str) -> str:
        """Transcribe a single audio file via Whisper API."""
        with open(audio_path, "rb") as f:
            response = await self._client.audio.transcriptions.create(
                model="whisper-1",
                file=f,
                language=language,
                response_format="text",
            )
        transcript = str(response).strip()
        logger.info("whisper_chunk_done", chars=len(transcript))
        return transcript

    async def _transcribe_chunked(self, audio_path: str, language: str) -> str:
        """
        Split audio into chunks and transcribe each one.
        Returns joined transcript in chronological order.
        """
        duration = self._get_audio_duration(audio_path)
        n_chunks = math.ceil(duration / CHUNK_DURATION_SECONDS)
        logger.info(
            "whisper_chunking",
            duration_min=round(duration / 60, 1),
            n_chunks=n_chunks,
        )

        chunk_paths = self._split_audio(audio_path, n_chunks, duration)
        try:
            # Transcribe all chunks concurrently (bounded by semaphore)
            sem = asyncio.Semaphore(3)  # max 3 parallel Whisper requests

            async def transcribe_with_sem(path: str) -> str:
                async with sem:
                    return await self._transcribe_file(path, language)

            parts = await asyncio.gather(
                *[transcribe_with_sem(p) for p in chunk_paths],
                return_exceptions=False,
            )
            transcript = " ".join(str(p) for p in parts if p)
            logger.info("whisper_chunked_done", total_chars=len(transcript))
            return transcript
        finally:
            # Clean up chunk files
            for path in chunk_paths:
                try:
                    os.unlink(path)
                except OSError:
                    pass

    def _get_audio_duration(self, audio_path: str) -> float:
        """Use ffprobe to get audio duration in seconds."""
        result = subprocess.run(
            [
                "ffprobe", "-v", "quiet",
                "-print_format", "json",
                "-show_streams",
                audio_path,
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode != 0:
            # Fall back to estimating from file size
            return os.path.getsize(audio_path) / (128 * 1024 / 8)

        import json
        try:
            info = json.loads(result.stdout)
            for stream in info.get("streams", []):
                if "duration" in stream:
                    return float(stream["duration"])
        except (json.JSONDecodeError, KeyError, ValueError):
            pass
        return 1200.0  # Default to 20 min if we can't determine

    def _split_audio(
        self, audio_path: str, n_chunks: int, total_duration: float
    ) -> list[str]:
        """Split audio into equal chunks using ffmpeg. Returns list of chunk paths."""
        chunk_duration = total_duration / n_chunks
        tmp_dir = tempfile.mkdtemp(prefix="reelmind_chunks_")
        chunk_paths = []

        for i in range(n_chunks):
            start = i * chunk_duration
            out_path = os.path.join(tmp_dir, f"chunk_{i:03d}.mp3")

            cmd = [
                "ffmpeg", "-y",
                "-i", audio_path,
                "-ss", str(start),
                "-t", str(chunk_duration),
                "-ac", "1",        # mono
                "-ar", "16000",    # 16kHz — Whisper's native rate
                "-b:a", "64k",     # lower bitrate to reduce size
                out_path,
            ]
            result = subprocess.run(cmd, capture_output=True, timeout=120)
            if result.returncode == 0 and os.path.exists(out_path):
                chunk_paths.append(out_path)
            else:
                logger.warning("ffmpeg_chunk_failed", chunk=i, stderr=result.stderr.decode())

        return chunk_paths


# Module-level singleton
_service: WhisperTranscriptionService | None = None


def get_whisper_service() -> WhisperTranscriptionService:
    global _service
    if _service is None:
        _service = WhisperTranscriptionService()
    return _service
