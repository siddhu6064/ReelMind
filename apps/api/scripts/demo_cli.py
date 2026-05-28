"""
scripts/demo_cli.py — Phase 3 completion gate.

Paste a video URL → runs the full pipeline → prints the structured note.
No auth, no DB, no queue. Just the raw pipeline for validation.

Usage:
    cd apps/api
    source .venv/bin/activate
    python scripts/demo_cli.py https://www.youtube.com/watch?v=dQw4w9WgXcQ
    python scripts/demo_cli.py  # interactive prompt
"""
from __future__ import annotations

import asyncio
import json
import sys
import time

# ── Color helpers ─────────────────────────────────────────────────────────────
BOLD   = "\033[1m"
GREEN  = "\033[32m"
CYAN   = "\033[36m"
YELLOW = "\033[33m"
DIM    = "\033[2m"
RESET  = "\033[0m"

def h1(text: str) -> None:
    print(f"\n{BOLD}{CYAN}{'─' * 60}{RESET}")
    print(f"{BOLD}{CYAN}  {text}{RESET}")
    print(f"{BOLD}{CYAN}{'─' * 60}{RESET}")

def h2(text: str) -> None:
    print(f"\n{BOLD}{YELLOW}▶ {text}{RESET}")

def ok(text: str) -> None:
    print(f"  {GREEN}✓{RESET} {text}")

def dim(text: str) -> None:
    print(f"  {DIM}{text}{RESET}")


async def run_pipeline(url: str) -> None:
    print(f"\n{BOLD}ReelMind Demo CLI{RESET}")
    print(f"URL: {DIM}{url}{RESET}\n")

    from app.services.adapters import get_adapter, is_supported_url
    from app.services.note_generator import get_note_generator
    from app.services.embedding import get_embedding_service
    from app.services.transcription.whisper import get_whisper_service

    if not is_supported_url(url):
        print(f"✗ Unsupported URL. Supported: YouTube, Instagram, TikTok, Twitter, Facebook")
        sys.exit(1)

    # ── Stage 1: Fetch metadata ───────────────────────────────────────────────
    h2("Stage 1: Fetching metadata...")
    t0 = time.perf_counter()
    adapter = get_adapter(url)
    video_meta = await adapter.fetch_metadata(url)
    elapsed = round(time.perf_counter() - t0, 1)

    ok(f"Title:    {video_meta.title}")
    ok(f"Platform: {video_meta.platform.value}")
    ok(f"Channel:  {video_meta.channel_name}")
    ok(f"Duration: {video_meta.duration_seconds}s")
    ok(f"Caption source: {video_meta.caption_source}")
    dim(f"({elapsed}s)")

    # ── Stage 2: Transcript ───────────────────────────────────────────────────
    h2("Stage 2: Getting transcript...")
    t0 = time.perf_counter()

    if video_meta.official_transcript:
        transcript = video_meta.official_transcript
        ok(f"Official captions ({len(transcript)} chars)")
    elif video_meta.audio_file_path:
        ok("No official captions — running Whisper...")
        whisper = get_whisper_service()
        transcript = await whisper.transcribe(video_meta.audio_file_path)
        ok(f"Whisper transcript ({len(transcript)} chars)")
    else:
        transcript = ""
        print("  ⚠ No transcript source available")

    elapsed = round(time.perf_counter() - t0, 1)
    dim(f"({elapsed}s)")

    # ── Stage 3: GPT-4o note generation ──────────────────────────────────────
    h2("Stage 3: Generating structured note (GPT-4o)...")
    t0 = time.perf_counter()
    generator = get_note_generator()
    note_output = await generator.generate(
        transcript=transcript,
        title=video_meta.title,
        duration_seconds=video_meta.duration_seconds,
        platform=video_meta.platform.value,
        description=video_meta.description,
    )
    fields = generator.to_note_fields(note_output, video_meta.duration_seconds)
    elapsed = round(time.perf_counter() - t0, 1)
    ok(f"Generated: {len(fields['key_points'])} key points, {len(fields['action_items'])} action items, {len(fields['tags'])} tags")
    dim(f"({elapsed}s)")

    # ── Stage 4: Embedding ────────────────────────────────────────────────────
    h2("Stage 4: Generating embedding...")
    t0 = time.perf_counter()
    embed_text = " ".join([fields["tldr"]] + [kp.text for kp in fields["key_points"]])
    embedding_svc = get_embedding_service()
    vector = await embedding_svc.embed_text_safe(embed_text)
    elapsed = round(time.perf_counter() - t0, 1)
    ok(f"Embedding: {len(vector)}-dim vector")
    dim(f"({elapsed}s)")

    # ── Print full structured note ────────────────────────────────────────────
    h1("STRUCTURED NOTE OUTPUT")

    print(f"\n{BOLD}Title:{RESET} {video_meta.title}")
    print(f"{BOLD}Platform:{RESET} {video_meta.platform.value.upper()}")
    print(f"{BOLD}Duration:{RESET} {video_meta.duration_seconds}s")

    print(f"\n{BOLD}TL;DR:{RESET}")
    print(f"  {fields['tldr']}")

    print(f"\n{BOLD}Key Points:{RESET}")
    for kp in fields["key_points"]:
        print(f"  [{kp.timestamp}] {kp.text}")

    if fields["quotes"]:
        print(f"\n{BOLD}Quotes:{RESET}")
        for q in fields["quotes"]:
            speaker = f" — {q.speaker}" if q.speaker else ""
            print(f'  "{q.text}"{speaker}')

    print(f"\n{BOLD}Action Items:{RESET}")
    for ai in fields["action_items"]:
        print(f"  • {ai.text}")

    print(f"\n{BOLD}Tags:{RESET} {', '.join(fields['tags'])}")
    print(f"\n{BOLD}Embedding:{RESET} {len(vector)}-dim vector ({'ready' if vector else 'FAILED'})")

    print(f"\n{GREEN}{BOLD}✓ Pipeline complete!{RESET}\n")

    # ── Write JSON to file for inspection ────────────────────────────────────
    output = {
        "title": video_meta.title,
        "platform": video_meta.platform.value,
        "duration_seconds": video_meta.duration_seconds,
        "tldr": fields["tldr"],
        "key_points": [{"text": kp.text, "timestamp": kp.timestamp} for kp in fields["key_points"]],
        "quotes": [{"text": q.text, "speaker": q.speaker} for q in fields["quotes"]],
        "action_items": [ai.text for ai in fields["action_items"]],
        "tags": fields["tags"],
        "embedding_dims": len(vector),
    }
    with open("/tmp/reelmind_demo_output.json", "w") as f:
        json.dump(output, f, indent=2)
    dim("Full output saved to /tmp/reelmind_demo_output.json")


async def main() -> None:
    if len(sys.argv) > 1:
        url = sys.argv[1]
    else:
        url = input("Paste a video URL: ").strip()
        if not url:
            print("No URL provided.")
            sys.exit(1)

    # Bootstrap minimal config (no full FastAPI app needed)
    import os
    from dotenv import load_dotenv
    load_dotenv()

    await run_pipeline(url)


if __name__ == "__main__":
    asyncio.run(main())
