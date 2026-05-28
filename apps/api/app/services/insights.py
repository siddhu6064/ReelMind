"""
AI Insights service.
After a note is processed, generates:
  1. "What you can do with this note" — 3-5 concrete suggestions
  2. Related notes — via vector similarity (semantic_search)
"""
from __future__ import annotations

from typing import Any

import structlog
from openai import AsyncOpenAI

from app.config import settings
from app.models.note import NoteDocument
from app.services.semantic_search import find_related_notes

logger = structlog.get_logger(__name__)

_INSIGHTS_SYSTEM = """You are ReelMind AI. Given a structured video note, suggest 3-5 specific, actionable next steps the user can take with the content of this note.

Return ONLY a JSON array of suggestion strings. Each suggestion should be:
- Specific to the video content (reference actual topics/advice from the note)
- Actionable within 1 week
- Written as a direct suggestion: "Try X", "Share this with Y", "Apply Z to your current project"

Example: ["Try the 80/20 index fund allocation described in the note", "Share the compound interest rule-of-72 with your partner", "Set up automatic monthly investment contributions this weekend"]

Return ONLY the JSON array, no other text."""


class InsightsService:

    def __init__(self) -> None:
        self._client = AsyncOpenAI(api_key=settings.openai_api_key)

    async def generate_insights(self, note: NoteDocument) -> list[str]:
        """Generate 3-5 "what to do with this note" suggestions."""
        if not note.tldr and not note.key_points:
            return []

        prompt = self._build_prompt(note)

        try:
            response = await self._client.chat.completions.create(
                model=settings.openai_model,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": _INSIGHTS_SYSTEM},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=400,
                temperature=0.6,
            )

            import json
            raw = response.choices[0].message.content or "[]"
            data = json.loads(raw)

            # Handle both array and {"suggestions": [...]} response shapes
            if isinstance(data, list):
                suggestions = data
            elif isinstance(data, dict):
                suggestions = data.get("suggestions", data.get("items", []))
            else:
                suggestions = []

            # Clean and limit
            suggestions = [str(s).strip() for s in suggestions if s][:5]
            logger.info("insights_generated", note_id=str(note.id), count=len(suggestions))
            return suggestions

        except Exception as e:
            logger.error("insights_generation_failed", note_id=str(note.id), error=str(e))
            return []

    async def get_related_notes(
        self, note: NoteDocument, top_k: int = 5
    ) -> list[dict[str, Any]]:
        """Find related notes via vector similarity search."""
        return await find_related_notes(note=note, top_k=top_k)

    def _build_prompt(self, note: NoteDocument) -> str:
        parts = [
            f"Video: {note.title}",
            f"TL;DR: {note.tldr}",
        ]
        if note.key_points:
            parts.append("Key points:")
            for kp in note.key_points[:5]:
                parts.append(f"  - {kp.text}")
        if note.action_items:
            parts.append("Suggested actions from video:")
            for ai in note.action_items:
                parts.append(f"  - {ai.text}")
        if note.tags:
            parts.append(f"Tags: {', '.join(note.tags)}")
        return "\n".join(parts)


# Module-level singleton
_service: InsightsService | None = None


def get_insights_service() -> InsightsService:
    global _service
    if _service is None:
        _service = InsightsService()
    return _service
