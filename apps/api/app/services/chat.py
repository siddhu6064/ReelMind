"""
AI Chat service.
Two modes:
  1. Per-note chat — full NoteDocument as context, answers questions about one video
  2. Library chat  — top-K vector search → GPT-4o with multiple note summaries (Pro)

Both stream responses via Server-Sent Events (SSE).
"""
from __future__ import annotations

from typing import AsyncGenerator

import structlog
from openai import AsyncOpenAI

from app.config import settings
from app.models.note import NoteDocument
from app.services.embedding import get_embedding_service
from app.services.semantic_search import search_notes_by_embedding

logger = structlog.get_logger(__name__)

_PER_NOTE_SYSTEM = """You are ReelMind AI, a helpful assistant that answers questions about video content.
You have access to the user's structured notes from a specific video.
Answer questions accurately based on the note content. If the answer isn't in the notes, say so clearly.
Be concise but thorough. Reference specific timestamps when relevant."""

_LIBRARY_SYSTEM = """You are ReelMind AI, a helpful assistant with access to the user's video note library.
You will be given summaries of the most relevant notes from their library.
Answer the user's question by synthesizing information from these notes.
Always cite which note(s) your answer comes from.
If the library doesn't contain relevant information, say so honestly."""


class ChatService:

    def __init__(self) -> None:
        self._client = AsyncOpenAI(api_key=settings.openai_api_key)
        self._embedding_svc = get_embedding_service()

    # ── Per-note chat ─────────────────────────────────────────────────────────

    async def stream_note_chat(
        self,
        note: NoteDocument,
        user_message: str,
        chat_history: list[dict] | None = None,
    ) -> AsyncGenerator[str, None]:
        """
        Stream a GPT-4o response about a specific note.
        Yields text chunks as they arrive.
        """
        context = self._build_note_context(note)
        messages = [
            {"role": "system", "content": _PER_NOTE_SYSTEM + "\n\n" + context},
            *(chat_history or []),
            {"role": "user", "content": user_message},
        ]

        logger.info(
            "note_chat_start",
            note_id=str(note.id),
            msg_chars=len(user_message),
        )

        async for chunk in self._stream(messages):
            yield chunk

    def _build_note_context(self, note: NoteDocument) -> str:
        """Format NoteDocument as a rich context string for GPT-4o."""
        lines = [
            f"VIDEO: {note.title}",
            f"PLATFORM: {note.platform.value}",
            f"URL: {note.source_url}",
            f"DURATION: {note.duration_formatted or 'unknown'}",
            f"\nTL;DR: {note.tldr}",
            "\nKEY POINTS:",
        ]
        for kp in note.key_points:
            lines.append(f"  [{kp.timestamp}] {kp.text}")

        if note.quotes:
            lines.append("\nQUOTES:")
            for q in note.quotes:
                speaker = f" — {q.speaker}" if q.speaker else ""
                ts = f" [{q.timestamp}]" if q.timestamp else ""
                lines.append(f'  "{q.text}"{speaker}{ts}')

        if note.action_items:
            lines.append("\nACTION ITEMS:")
            for ai in note.action_items:
                lines.append(f"  • {ai.text}")

        if note.tags:
            lines.append(f"\nTAGS: {', '.join(note.tags)}")

        if note.transcript:
            lines.append(f"\nFULL TRANSCRIPT:\n{note.transcript[:8000]}")

        if note.user_notes:
            lines.append(f"\nUSER NOTES:\n{note.user_notes}")

        return "\n".join(lines)

    # ── Library-wide RAG chat (Pro only) ──────────────────────────────────────

    async def stream_library_chat(
        self,
        owner_id: str,
        user_message: str,
        chat_history: list[dict] | None = None,
    ) -> AsyncGenerator[str, None]:
        """
        Stream a GPT-4o response using top-K relevant notes as context.
        Requires the user's query to be embedded and vector searched first.
        """
        # Embed the user's question
        query_vector = await self._embedding_svc.embed_text_safe(user_message)

        if not query_vector:
            yield "I'm having trouble searching your library right now. Please try again."
            return

        # Retrieve top-5 most relevant notes
        similar_notes = await search_notes_by_embedding(
            owner_id=owner_id,
            query_vector=query_vector,
            top_k=5,
        )

        if not similar_notes:
            yield "I couldn't find any notes in your library relevant to that question. Try saving more videos on this topic!"
            return

        # Fetch full NoteDocuments for context
        note_ids = [str(n["_id"]) for n in similar_notes]
        notes = []
        for nid in note_ids:
            from beanie import PydanticObjectId
            note = await NoteDocument.get(PydanticObjectId(nid))
            if note:
                notes.append(note)

        context = self._build_library_context(notes)
        messages = [
            {"role": "system", "content": _LIBRARY_SYSTEM + "\n\n" + context},
            *(chat_history or []),
            {"role": "user", "content": user_message},
        ]

        logger.info(
            "library_chat_start",
            owner_id=owner_id,
            notes_retrieved=len(notes),
            msg_chars=len(user_message),
        )

        async for chunk in self._stream(messages):
            yield chunk

    def _build_library_context(self, notes: list[NoteDocument]) -> str:
        parts = [f"LIBRARY CONTEXT — {len(notes)} relevant notes:\n"]
        for i, note in enumerate(notes, 1):
            parts.append(f"--- NOTE {i}: {note.title} ({note.platform.value}) ---")
            parts.append(f"TL;DR: {note.tldr}")
            if note.key_points:
                parts.append("Key points:")
                for kp in note.key_points[:4]:
                    parts.append(f"  [{kp.timestamp}] {kp.text}")
            if note.action_items:
                parts.append("Actions:")
                for ai in note.action_items[:3]:
                    parts.append(f"  • {ai.text}")
            parts.append("")
        return "\n".join(parts)

    # ── Shared streaming helper ───────────────────────────────────────────────

    async def _stream(self, messages: list[dict]) -> AsyncGenerator[str, None]:
        stream = await self._client.chat.completions.create(
            model=settings.openai_model,
            messages=messages,
            stream=True,
            max_tokens=1500,
            temperature=0.5,
        )
        async for chunk in stream:
            delta = chunk.choices[0].delta
            if delta.content:
                yield delta.content


# Module-level singleton
_service: ChatService | None = None


def get_chat_service() -> ChatService:
    global _service
    if _service is None:
        _service = ChatService()
    return _service
