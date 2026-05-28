"""
Embedding service — OpenAI text-embedding-3-small.
Generates 1536-dimensional vectors stored on NoteDocument.embeddings.
Used for semantic search and related-note discovery.
"""
from __future__ import annotations

import structlog
from openai import AsyncOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import settings

logger = structlog.get_logger(__name__)

EMBEDDING_DIMENSIONS = 1536
MAX_EMBED_CHARS = 8_000  # ~2k tokens — well within model limits


class EmbeddingService:

    def __init__(self) -> None:
        self._client = AsyncOpenAI(api_key=settings.openai_api_key)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=15),
        reraise=True,
    )
    async def embed_text(self, text: str) -> list[float]:
        """
        Generate a 1536-dim embedding vector for the given text.
        Returns an empty list on unrecoverable failure (note is saved without vector).
        """
        if not text or not text.strip():
            logger.warning("embed_text_empty_input")
            return []

        # Truncate to keep within token limits
        truncated = text[:MAX_EMBED_CHARS]

        response = await self._client.embeddings.create(
            model=settings.openai_embedding_model,
            input=truncated,
            dimensions=EMBEDDING_DIMENSIONS,
        )

        vector = response.data[0].embedding
        logger.info(
            "embedding_generated",
            dims=len(vector),
            input_chars=len(truncated),
        )
        return vector

    async def embed_text_safe(self, text: str) -> list[float]:
        """
        Like embed_text() but never raises — returns [] on failure.
        Used in the worker pipeline so embedding failure doesn't fail the whole job.
        """
        try:
            return await self.embed_text(text)
        except Exception as e:
            logger.error("embedding_failed_non_fatal", error=str(e))
            return []


# Module-level singleton
_service: EmbeddingService | None = None


def get_embedding_service() -> EmbeddingService:
    global _service
    if _service is None:
        _service = EmbeddingService()
    return _service
