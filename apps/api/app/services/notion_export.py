"""
Notion export service.
Converts a NoteDocument into a Notion page and creates it in the
user's selected Notion workspace via the Notion API.

OAuth flow:
  1. User clicks "Connect Notion" → redirected to Notion OAuth
  2. Notion redirects back with ?code=… to /notion/callback
  3. We exchange code for access_token and store on UserDocument.notion
  4. Export endpoint uses stored access_token to create pages
"""
from __future__ import annotations

import httpx
import structlog

from app.config import settings
from app.utils.crypto import decrypt_token
from app.models.note import NoteDocument
from app.models.user import UserDocument, NotionConnection

logger = structlog.get_logger(__name__)

NOTION_API_BASE = "https://api.notion.com/v1"
NOTION_VERSION = "2022-06-28"
NOTION_AUTH_URL = "https://api.notion.com/v1/oauth/authorize"
NOTION_TOKEN_URL = "https://api.notion.com/v1/oauth/token"


class NotionExportService:

    # ── OAuth flow ────────────────────────────────────────────────────────────

    def build_auth_url(self, state: str) -> str:
        """Return the Notion OAuth authorization URL."""
        params = {
            "client_id": settings.notion_client_id,
            "redirect_uri": settings.notion_redirect_uri,
            "response_type": "code",
            "owner": "user",
            "state": state,
        }
        query = "&".join(f"{k}={v}" for k, v in params.items())
        return f"{NOTION_AUTH_URL}?{query}"

    async def exchange_code(self, code: str) -> NotionConnection:
        """Exchange OAuth code for access token. Returns NotionConnection."""
        import base64
        credentials = f"{settings.notion_client_id}:{settings.notion_client_secret}"
        encoded = base64.b64encode(credentials.encode()).decode()

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                NOTION_TOKEN_URL,
                headers={
                    "Authorization": f"Basic {encoded}",
                    "Content-Type": "application/json",
                    "Notion-Version": NOTION_VERSION,
                },
                json={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": settings.notion_redirect_uri,
                },
            )
            resp.raise_for_status()
            data = resp.json()

        return NotionConnection(
            access_token=data.get("access_token", ""),
            workspace_id=data.get("workspace_id", ""),
            workspace_name=data.get("workspace_name", ""),
            bot_id=data.get("bot_id", ""),
        )

    # ── Export a note ─────────────────────────────────────────────────────────

    async def export_note(
        self,
        note: NoteDocument,
        user: UserDocument,
        parent_page_id: str | None = None,
    ) -> str:
        """
        Create a Notion page from a NoteDocument.
        Returns the URL of the created Notion page.
        Raises ValueError if user has no Notion connection.
        """
        if not user.notion or not user.notion.access_token:
            raise ValueError("User has no connected Notion workspace")

        token = decrypt_token(user.notion.access_token) or user.notion.access_token
        page = self._build_notion_page(note, parent_page_id)

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{NOTION_API_BASE}/pages",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                    "Notion-Version": NOTION_VERSION,
                },
                json=page,
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json()

        page_url = data.get("url", "")
        logger.info("notion_page_created", note_id=str(note.id), url=page_url)
        return page_url

    # ── Page builder ──────────────────────────────────────────────────────────

    def _build_notion_page(self, note: NoteDocument, parent_page_id: str | None) -> dict:
        """Build a Notion page payload from a NoteDocument."""

        # Parent — use provided page_id or workspace root
        if parent_page_id:
            parent = {"type": "page_id", "page_id": parent_page_id}
        else:
            parent = {"type": "workspace", "workspace": True}

        # Properties
        properties = {
            "title": {
                "title": [{"type": "text", "text": {"content": note.title[:2000]}}]
            }
        }

        # Build content blocks
        children = []

        # Metadata callout
        children.append({
            "object": "block",
            "type": "callout",
            "callout": {
                "icon": {"type": "emoji", "emoji": self._platform_emoji(note.platform.value)},
                "color": "gray_background",
                "rich_text": [
                    {"type": "text", "text": {"content": f"{note.platform.value.title()} · {note.duration_formatted or 'unknown'} · "}},
                    {"type": "text", "text": {"content": note.source_url, "link": {"url": note.source_url}}, "annotations": {"color": "blue"}},
                ],
            },
        })

        # TL;DR
        if note.tldr:
            children.append(_heading("TL;DR"))
            children.append(_paragraph(note.tldr))

        # Key points
        if note.key_points:
            children.append(_heading("Key Points"))
            for kp in note.key_points:
                children.append({
                    "object": "block",
                    "type": "bulleted_list_item",
                    "bulleted_list_item": {
                        "rich_text": [
                            {"type": "text", "text": {"content": f"[{kp.timestamp}] "}, "annotations": {"code": True, "color": "purple"}},
                            {"type": "text", "text": {"content": kp.text}},
                        ]
                    },
                })

        # Action items (as To-dos)
        if note.action_items:
            children.append(_heading("Action Items"))
            for ai in note.action_items:
                children.append({
                    "object": "block",
                    "type": "to_do",
                    "to_do": {
                        "checked": ai.completed,
                        "rich_text": [{"type": "text", "text": {"content": ai.text}}],
                    },
                })

        # Quotes
        if note.quotes:
            children.append(_heading("Notable Quotes"))
            for q in note.quotes:
                speaker_suffix = f" — {q.speaker}" if q.speaker else ""
                ts_suffix = f" [{q.timestamp}]" if q.timestamp else ""
                children.append({
                    "object": "block",
                    "type": "quote",
                    "quote": {
                        "rich_text": [
                            {"type": "text", "text": {"content": f'"{q.text}"{speaker_suffix}{ts_suffix}'}},
                        ]
                    },
                })

        # Tags
        if note.tags:
            children.append(_paragraph(f"Tags: {' '.join('#' + t for t in note.tags)}"))

        # User notes
        if note.user_notes:
            children.append(_heading("My Notes"))
            children.append(_paragraph(note.user_notes[:2000]))

        # Notion has a 100-block limit per request; truncate if needed
        children = children[:98]

        return {"parent": parent, "properties": properties, "children": children}

    def _platform_emoji(self, platform: str) -> str:
        return {"youtube": "▶️", "instagram": "📸", "tiktok": "🎵", "twitter": "🐦", "facebook": "👤"}.get(platform, "🎬")


def _heading(text: str) -> dict:
    return {
        "object": "block",
        "type": "heading_2",
        "heading_2": {"rich_text": [{"type": "text", "text": {"content": text}}]},
    }


def _paragraph(text: str) -> dict:
    return {
        "object": "block",
        "type": "paragraph",
        "paragraph": {"rich_text": [{"type": "text", "text": {"content": text[:2000]}}]},
    }


# Module-level singleton
_service: NotionExportService | None = None


def get_notion_service() -> NotionExportService:
    global _service
    if _service is None:
        _service = NotionExportService()
    return _service
