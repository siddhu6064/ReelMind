"""
Note generation service.
Sends transcript + metadata to GPT-4o and returns a structured NoteOutput.
Uses JSON mode with strict schema validation.
Cost target: < $0.04 per note.
"""
from __future__ import annotations

import json

import structlog
import sentry_sdk
from openai import AsyncOpenAI
from pydantic import BaseModel, Field, ValidationError
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import settings
from app.models.note import ActionItem, KeyPoint, Quote

logger = structlog.get_logger(__name__)

# ── Output schema returned by GPT-4o ─────────────────────────────────────────

class NoteOutput(BaseModel):
    """Structured output from GPT-4o note generation."""
    tldr: str = Field(..., description="2-4 sentence summary, max 120 words")
    key_points: list[dict] = Field(..., description="4-10 key points with timestamp")
    quotes: list[dict] = Field(default_factory=list)
    action_items: list[str] = Field(..., description="2-5 first-person action items")
    suggested_tags: list[str] = Field(..., description="3-8 lowercase tags")


# ── System prompt ─────────────────────────────────────────────────────────────

_SYSTEM_PROMPT = """You are ReelMind, an expert at distilling video content into structured, actionable knowledge.

Given a video transcript and metadata, extract a structured note following this EXACT JSON schema:

{
  "tldr": "string — 2-4 sentence summary under 120 words. Capture what the video is about and why it matters.",
  "key_points": [
    {
      "text": "string — a specific insight, fact, or lesson from the video (1-2 sentences)",
      "timestamp": "string — MM:SS or HH:MM:SS format (must reference a real moment in the transcript)",
      "timestamp_seconds": integer
    }
  ],
  "quotes": [
    {
      "text": "string — verbatim or near-verbatim quote from the speaker",
      "speaker": "string or null — speaker name if known",
      "timestamp": "string or null — MM:SS format",
      "timestamp_seconds": integer or null
    }
  ],
  "action_items": [
    "string — concrete first-person action starting with a verb: 'Do X', 'Try Y', 'Review Z'"
  ],
  "suggested_tags": ["lowercase-hyphenated-tags"]
}

RULES:
- key_points: 4-10 items, ordered chronologically. Each must be grounded to a real timestamp.
- action_items: 2-5 items. Must be IMMEDIATELY actionable in first person. NOT "the speaker recommends X" but "Do X".
- suggested_tags: 3-8 tags. Mix topic, format, and context tags. Always lowercase.
- quotes: Only include genuinely memorable or important quotes. Can be empty [].
- tldr: Dense, informative. No filler like "In this video, the creator...".
- timestamps: MUST correspond to actual content in the transcript. Never hallucinate timestamps.
- Respond ONLY with the JSON object. No markdown fences. No explanation."""


_FEW_SHOT_EXAMPLE = """
EXAMPLE INPUT:
Title: "The ONE investing mistake costing you thousands"
Duration: 8:32
Transcript excerpt: "[0:30] Most people think diversification means buying lots of stocks. That's wrong... [2:15] The real mistake is holding cash that's losing value to inflation every single year... [5:40] Here's what I do instead: I put 80% in index funds, 20% in bonds..."

EXAMPLE OUTPUT:
{
  "tldr": "Most investors misunderstand diversification and unknowingly let inflation erode their cash savings. The video explains why holding excess cash is the most common — and costly — investing mistake, and presents a simple 80/20 index fund strategy to fix it.",
  "key_points": [
    {"text": "Diversification doesn't mean buying many individual stocks — it means spreading risk across asset classes", "timestamp": "0:30", "timestamp_seconds": 30},
    {"text": "Cash held in savings accounts loses real value every year due to inflation, making it a silent wealth destroyer", "timestamp": "2:15", "timestamp_seconds": 135},
    {"text": "An 80% index fund / 20% bond allocation provides growth with downside protection for most investors", "timestamp": "5:40", "timestamp_seconds": 340}
  ],
  "quotes": [
    {"text": "Cash feels safe but it's actually the riskiest thing you can hold long term.", "speaker": null, "timestamp": "3:10", "timestamp_seconds": 190}
  ],
  "action_items": [
    "Calculate how much cash you're holding above a 3-month emergency fund",
    "Open a brokerage account and set up automatic monthly index fund contributions",
    "Review your current portfolio allocation and target 80% equities / 20% bonds"
  ],
  "suggested_tags": ["investing", "personal-finance", "index-funds", "inflation", "portfolio", "beginners"]
}"""


class NoteGenerationService:

    def __init__(self) -> None:
        self._client = AsyncOpenAI(api_key=settings.openai_api_key)
        self._consecutive_failures = 0
        self._MAX_CONSECUTIVE = 3

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=2, min=4, max=20),
        reraise=True,
    )
    async def generate(  # timeout enforced via openai client default (60s)
        self,
        transcript: str,
        title: str,
        duration_seconds: int,
        platform: str,
        description: str = "",
    ) -> NoteOutput:
        """
        Generate a structured note from video transcript + metadata.
        Returns NoteOutput with all fields populated.
        """
        # Truncate transcript to ~12k tokens to stay within context
        max_chars = 40_000
        if len(transcript) > max_chars:
            transcript = transcript[:max_chars] + "\n[transcript truncated for length]"

        user_message = self._build_user_message(
            transcript=transcript,
            title=title,
            duration_seconds=duration_seconds,
            platform=platform,
            description=description,
        )

        logger.info(
            "gpt4o_note_generation_start",
            title=title[:60],
            transcript_chars=len(transcript),
        )

        try:
            response = await self._client.chat.completions.create(
            model=settings.openai_model,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT + "\n\n" + _FEW_SHOT_EXAMPLE},
                {"role": "user", "content": user_message},
            ],
            max_tokens=settings.openai_max_tokens,
            temperature=0.3,   # low temp for consistent structured output
        )
        except Exception as exc:
            self._consecutive_failures += 1
            if self._consecutive_failures >= self._MAX_CONSECUTIVE:
                sentry_sdk.capture_message(
                    f"GPT-4o note generation failed {self._consecutive_failures} consecutive times",
                    level="error",
                    extras={"consecutive_failures": self._consecutive_failures},
                )
                logger.error("gpt4o_consecutive_failures_alert", count=self._consecutive_failures)
            raise

        # Reset failure counter on success
        self._consecutive_failures = 0
        raw_json = response.choices[0].message.content or "{}"
        usage = response.usage

        logger.info(
            "gpt4o_note_generation_done",
            prompt_tokens=usage.prompt_tokens if usage else 0,
            completion_tokens=usage.completion_tokens if usage else 0,
        )

        return self._parse_and_validate(raw_json, title)

    def _build_user_message(
        self,
        transcript: str,
        title: str,
        duration_seconds: int,
        platform: str,
        description: str,
    ) -> str:
        h, rem = divmod(duration_seconds, 3600)
        m, s = divmod(rem, 60)
        duration_str = f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"

        parts = [
            f"Title: {title}",
            f"Platform: {platform}",
            f"Duration: {duration_str}",
        ]
        if description:
            parts.append(f"Description: {description[:500]}")
        parts.append(f"\nTranscript:\n{transcript}")
        return "\n".join(parts)

    def _parse_and_validate(self, raw_json: str, title: str) -> NoteOutput:
        """Parse GPT-4o JSON response and validate against schema."""
        try:
            data = json.loads(raw_json)
        except json.JSONDecodeError as e:
            logger.error("gpt4o_json_parse_failed", error=str(e), raw=raw_json[:200])
            raise ValueError(f"GPT-4o returned invalid JSON: {e}") from e

        try:
            output = NoteOutput(**data)
        except ValidationError as e:
            logger.error("gpt4o_schema_validation_failed", errors=e.errors())
            # Attempt graceful recovery with defaults
            output = NoteOutput(
                tldr=data.get("tldr", f"Summary of: {title}"),
                key_points=data.get("key_points", []),
                quotes=data.get("quotes", []),
                action_items=data.get("action_items", ["Review this video"]),
                suggested_tags=data.get("suggested_tags", []),
            )

        return output

    def to_note_fields(
        self, output: NoteOutput, video_duration_seconds: int
    ) -> dict:
        """
        Convert NoteOutput to dict matching NoteDocument field names.
        Validates timestamps against video duration.
        """
        key_points = []
        for kp in output.key_points:
            ts_sec = int(kp.get("timestamp_seconds", 0))
            # Clamp timestamp to video duration
            ts_sec = min(ts_sec, max(0, video_duration_seconds - 1))
            timestamp = kp.get("timestamp", "0:00")
            key_points.append(KeyPoint(
                text=kp.get("text", ""),
                timestamp=timestamp,
                timestamp_seconds=ts_sec,
            ))

        quotes = []
        for q in output.quotes:
            ts_sec = q.get("timestamp_seconds")
            quotes.append(Quote(
                text=q.get("text", ""),
                speaker=q.get("speaker"),
                timestamp=q.get("timestamp"),
                timestamp_seconds=ts_sec,
            ))

        action_items = [
            ActionItem(text=ai) for ai in output.action_items if ai.strip()
        ]
        tags = [t.lower().replace(" ", "-")[:50] for t in output.suggested_tags]

        return {
            "tldr": output.tldr,
            "key_points": key_points,
            "quotes": quotes,
            "action_items": action_items,
            "tags": tags,
        }


# Module-level singleton
_service: NoteGenerationService | None = None


def get_note_generator() -> NoteGenerationService:
    global _service
    if _service is None:
        _service = NoteGenerationService()
    return _service
