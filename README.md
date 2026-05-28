# ReelMind

> Turn any video into structured, searchable knowledge — in under 60 seconds.

Share any YouTube, Instagram, TikTok, Twitter, or Facebook video to ReelMind. The app automatically generates a structured note with TL;DR, key points with timestamps, quotes, action items, and auto-tags using GPT-4o. Search, chat with, and export your entire knowledge library on web and mobile.

Part of the **Reel Suite** alongside [ReelRoutes](https://github.com/siddhu6064/ReelRoutes). One login, one subscription across both apps.

---

## Live

| Surface | URL |
|---|---|
| Web app | https://app.reelmind.app |
| API | https://api.reelmind.app |
| Landing page | https://reelmind.app |
| iOS | App Store — coming soon |
| Android | Google Play — coming soon |

---

## What it does

```
User shares video URL (or uses iOS/Android share sheet)
        ↓
Platform adapter fetches transcript + metadata
        ↓
GPT-4o generates: TL;DR · Key points with timestamps · Quotes · Action items · Tags
        ↓
OpenAI Embeddings (1536-dim) stored for semantic search
        ↓
WebSocket pushes "note ready" to web + Expo push notification to mobile
        ↓
User can: search · chat · export (Markdown, PDF, Notion) · organise into collections
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| API | Python 3.12 · FastAPI · Beanie ODM · ARQ workers |
| Database | MongoDB Atlas M10+ · Atlas Vector Search |
| Job queue | ARQ · Redis |
| AI | OpenAI GPT-4o · Whisper · text-embedding-3-small |
| Web | React 18 · Vite · TypeScript · Tailwind CSS · shadcn/ui |
| Mobile | Expo SDK 52 · React Native · iOS Share Extension · WorkManager |
| Auth | Clerk |
| File storage | Cloudflare R2 (thumbnails) |
| Billing | Stripe |
| Deployment | Railway (API + worker) · Vercel (web) · EAS (mobile) |
| Monitoring | Sentry · PostHog |

---

## Repository Structure

```
reelmind/
├── apps/
│   ├── api/                              # FastAPI backend (Python 3.12)
│   │   ├── app/
│   │   │   ├── main.py                   # App entry + middleware stack
│   │   │   ├── config.py                 # Pydantic settings (all env vars)
│   │   │   ├── auth.py                   # Clerk JWT verification
│   │   │   ├── database.py               # MongoDB Atlas + Beanie init
│   │   │   ├── dependencies.py           # FastAPI shared deps + body size limit
│   │   │   ├── exceptions.py             # Consistent {error, code, message} schema
│   │   │   ├── middleware.py             # RateLimitMiddleware + structured logging
│   │   │   ├── models/
│   │   │   │   ├── note.py               # NoteDocument (17 fields + embeddings[1536])
│   │   │   │   ├── collection.py         # CollectionDocument (smart_rules support)
│   │   │   │   ├── user.py               # UserDocument (tier, usage, push tokens)
│   │   │   │   └── job.py                # JobDocument (FSM: queued→running→done/failed)
│   │   │   ├── routers/
│   │   │   │   ├── notes.py              # Import, CRUD, search, Markdown/PDF/Notion export
│   │   │   │   ├── collections.py        # CRUD + add/remove notes + smart rules
│   │   │   │   ├── chat.py               # Streaming SSE: per-note + library RAG (Pro)
│   │   │   │   ├── billing.py            # Stripe checkout/webhook + Clerk user sync
│   │   │   │   ├── notion.py             # OAuth flow + Notion page export
│   │   │   │   ├── users.py              # Profile, push token registration
│   │   │   │   ├── jobs.py               # Job status + WebSocket endpoint
│   │   │   │   └── health.py             # Liveness + readiness probes
│   │   │   ├── services/
│   │   │   │   ├── adapters/             # YouTube, Instagram, TikTok, Twitter, Facebook
│   │   │   │   ├── transcription/        # Whisper (chunking for videos > 20 min)
│   │   │   │   ├── note_generator.py     # GPT-4o structured JSON output + Sentry alerting
│   │   │   │   ├── embedding.py          # text-embedding-3-small (1536-dim)
│   │   │   │   ├── semantic_search.py    # Atlas $vectorSearch (cosine similarity)
│   │   │   │   ├── chat.py               # Per-note chat + library-wide RAG
│   │   │   │   ├── thumbnail.py          # Cloudflare R2 upload
│   │   │   │   ├── stripe_billing.py     # Checkout, webhook, portal, subscription sync
│   │   │   │   ├── notion_export.py      # OAuth token exchange + Notion page builder
│   │   │   │   ├── push_notifications.py # Expo Push API + stale token pruning
│   │   │   │   ├── insights.py           # AI insights service
│   │   │   │   └── websocket.py          # ConnectionManager + progress broadcast
│   │   │   ├── utils/
│   │   │   │   ├── crypto.py             # Fernet encryption (Notion OAuth tokens)
│   │   │   │   └── url_security.py       # SSRF prevention (platform allowlist)
│   │   │   └── workers/
│   │   │       ├── process_note.py       # Full pipeline job (6 stages)
│   │   │       ├── monthly_reset.py      # ARQ cron — reset free-tier counters
│   │   │       └── job_worker.py         # WorkerSettings + cron schedule
│   │   ├── tests/                        # 231 integration tests (80%+ coverage)
│   │   │   ├── conftest.py               # mongomock-motor fixtures + test client
│   │   │   ├── factories.py              # Note, User, Collection, Job factories
│   │   │   ├── test_note_model.py
│   │   │   ├── test_collection_model.py
│   │   │   ├── test_user_model.py
│   │   │   ├── test_job_model.py
│   │   │   ├── test_cross_model.py
│   │   │   ├── test_phase3_pipeline.py
│   │   │   ├── test_billing.py
│   │   │   ├── test_phase6_mobile.py
│   │   │   └── test_security.py
│   │   ├── scripts/
│   │   │   ├── demo_cli.py               # Paste URL → print structured note
│   │   │   ├── seed_dev_data.py          # Seed local dev with sample notes
│   │   │   └── create_indexes.py         # Create all MongoDB + Vector Search indexes
│   │   ├── Procfile                      # api: uvicorn  |  worker: arq
│   │   ├── railway.toml
│   │   └── pyproject.toml
│   │
│   ├── web/                              # React + Vite web app
│   │   └── src/
│   │       ├── pages/
│   │       │   ├── LandingPage.tsx       # Public marketing page (reelmind.app)
│   │       │   ├── ImportPage.tsx        # URL paste + WebSocket progress + UpgradePrompt
│   │       │   ├── LibraryPage.tsx       # Grid + filter + semantic/keyword search + refresh
│   │       │   ├── NoteDetailPage.tsx    # All fields + embed + edit + PDF/MD/Notion export
│   │       │   ├── CollectionsPage.tsx   # DnD note assignment + smart collection creation
│   │       │   ├── CollectionDetailPage.tsx
│   │       │   ├── ChatPage.tsx          # Library-wide RAG chat (Pro)
│   │       │   └── SettingsPage.tsx      # Account + Notion OAuth + billing
│   │       ├── components/
│   │       │   ├── layout/AppLayout.tsx  # Sidebar + usage meter + nav
│   │       │   ├── notes/
│   │       │   │   ├── NoteCard.tsx
│   │       │   │   ├── VideoEmbed.tsx    # YouTube iframe + timestamp seek
│   │       │   │   ├── ProcessingProgress.tsx
│   │       │   │   └── InsightsPanel.tsx # Related notes + "what to do with this"
│   │       │   ├── chat/ChatPanel.tsx    # Streaming SSE chat
│   │       │   ├── search/SearchBar.tsx  # 300ms debounce, AI/keyword toggle
│   │       │   ├── billing/UpgradePrompt.tsx
│   │       │   └── ui/
│   │       │       ├── ErrorBoundary.tsx
│   │       │       └── SaveIndicator.tsx
│   │       ├── hooks/useAutoSave.ts      # 1s debounce auto-save
│   │       ├── stores/notes.ts           # Zustand + WebSocket event handling
│   │       └── lib/
│   │           ├── api.ts               # Axios + Clerk JWT interceptor
│   │           ├── ws.ts                # WebSocket client (auto-reconnect)
│   │           ├── analytics.ts         # PostHog typed event helpers
│   │           ├── pdf.ts               # @react-pdf/renderer note export
│   │           └── utils.ts
│   │
│   └── mobile/                           # Expo SDK 52 React Native
│       ├── app/
│       │   ├── _layout.tsx               # Clerk + share intent + Sentry + push timing
│       │   ├── (tabs)/
│       │   │   ├── _layout.tsx           # Bottom tab navigator (5 tabs)
│       │   │   ├── index.tsx             # Import tab + ShareHandler
│       │   │   ├── library.tsx           # FlashList + semantic search + filter sheet
│       │   │   ├── collections.tsx       # Collections list + create modal
│       │   │   ├── chat.tsx              # Library chat (Pro gate)
│       │   │   └── settings.tsx          # Account + usage + billing
│       │   ├── note/[id].tsx             # Note detail + edit + export + chat sheet
│       │   ├── collection/[id].tsx       # Collection detail + remove notes
│       │   └── +not-found.tsx
│       ├── components/
│       │   ├── ShareHandler.tsx          # iOS Share Extension handler (core mobile feature)
│       │   ├── NoteCard.tsx              # FlashList card + long-press delete
│       │   ├── VideoEmbed.tsx            # react-native-webview YouTube player
│       │   ├── ChatBottomSheet.tsx       # @gorhom/bottom-sheet streaming chat
│       │   └── ErrorBoundary.tsx         # Crash protection per-screen
│       ├── lib/
│       │   ├── api.ts                   # Axios + Clerk JWT + full REST client
│       │   ├── ws.ts                    # WebSocket (auto-reconnect)
│       │   ├── storage.ts               # AsyncStorage 50-note offline cache
│       │   ├── notifications.ts         # Expo Push token registration
│       │   ├── analytics.ts             # PostHog mobile (matches web event names)
│       │   └── backgroundTask.ts        # WorkManager / BGAppRefreshTask sync
│       ├── app.json                      # Expo config + App Group + intent filters
│       └── eas.json                      # EAS dev / preview / production profiles
│
├── packages/
│   └── shared/src/types.ts               # Shared TypeScript types (Note, Collection, Job…)
│
├── docs/
│   ├── deployment.md                     # Railway + Vercel + EAS full deploy guide
│   ├── atlas-vector-search-setup.md      # Step-by-step Atlas Vector Search index setup
│   ├── app-store-submission.md           # iOS + Android submission guide + review notes
│   └── stripe-disputes.md               # Chargeback handling process
│
├── .github/
│   ├── workflows/
│   │   ├── ci.yml                        # Lint + 231 tests + typecheck (every push/PR)
│   │   ├── deploy.yml                    # Railway + Vercel deploy (main/develop branches)
│   │   └── eas-build.yml                 # EAS Build iOS + Android (mobile changes)
│   └── SECRETS.md                        # Required GitHub secrets documentation
│
├── .env.example                          # All required environment variables
├── .env.staging.example                  # Staging-specific overrides
├── pnpm-workspace.yaml
├── tsconfig.base.json
├── eslint.config.mjs
├── CHANGELOG.md
└── README.md
```

---

## Local Development

### Prerequisites

| Tool | Version |
|---|---|
| Node.js | >= 20 |
| pnpm | >= 9 |
| Python | >= 3.12 |
| Poetry | >= 1.8 |
| Docker | any (for Redis) |

### 1. Clone and install

```bash
git clone https://github.com/siddhu6064/ReelMind.git
cd ReelMind
pnpm install
```

### 2. Python environment

```bash
cd apps/api
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install poetry
poetry install
```

### 3. Environment variables

```bash
cp .env.example .env
# Fill in: MONGODB_URL, CLERK_*, OPENAI_API_KEY, CLOUDFLARE_R2_*, STRIPE_*, NOTION_*
```

### 4. Start Redis

```bash
docker run -d -p 6379:6379 redis:7-alpine
```

### 5. Run all services

```bash
# Terminal 1 — API
cd apps/api && source .venv/bin/activate
uvicorn app.main:app --reload --port 8000

# Terminal 2 — ARQ Worker
cd apps/api && source .venv/bin/activate
arq app.workers.job_worker.WorkerSettings

# Terminal 3 — Web (http://localhost:5173)
pnpm dev:web

# Terminal 4 — Mobile (optional)
cd apps/mobile && npx expo start
```

### 6. Demo CLI

```bash
cd apps/api && source .venv/bin/activate
python scripts/demo_cli.py "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
# Paste URL → prints full structured note to terminal
```

### 7. Run tests

```bash
cd apps/api && poetry run pytest tests/ -v --cov=app --cov-fail-under=80
# 231 tests across 10 test files
```

---

## Key Features

### Web

| Feature | Detail |
|---|---|
| Import | URL paste + platform badge + 6-stage WebSocket progress |
| Library | Masonry grid · platform/tag/date filter · AI + keyword search · refresh |
| Note detail | All fields · YouTube embed + timestamp seek · inline edit + auto-save |
| AI Insights | Related notes carousel · "what to do with this" suggestions |
| AI Chat | Per-note (full transcript) + library-wide RAG — streaming SSE |
| Collections | Create/edit/delete · drag-and-drop note assignment · smart rules (auto-tag) |
| Export | Markdown (.md) · PDF (@react-pdf/renderer) · Notion push |
| Settings | Clerk account · usage meter · Notion OAuth · Stripe billing |

### Mobile

| Feature | Detail |
|---|---|
| Share Extension | iOS Share Extension + Android intent filter — THE core mobile feature |
| Library | FlashList · AI + keyword search · platform/sort filter sheet · offline cache |
| Note detail | All fields · collapsible sections · timestamp → video · edit mode · export |
| Video player | Inline YouTube player (react-native-webview) |
| Collections | Create + smart collections · collection detail screen |
| AI Chat | Per-note bottom sheet + library-wide (Pro) |
| Offline | AsyncStorage 50-note cache · stale indicator |
| Push | Expo Push notifications · per-device token management |
| Background | WorkManager (Android) + BGAppRefreshTask (iOS) for background sync |

---

## Tiers

| Feature | Free | Pro ($9.99/month) |
|---|---|---|
| Notes per month | 10 | Unlimited |
| Collections | 3 | Unlimited |
| Per-note AI chat | ✓ | ✓ |
| Library-wide AI chat | — | ✓ |
| Markdown export | ✓ | ✓ |
| PDF export | ✓ | ✓ |
| Notion export | — | ✓ |
| Processing priority | Standard | Priority |

---

## Deployment

Full guide in [`docs/deployment.md`](docs/deployment.md).

| Service | Platform | Trigger |
|---|---|---|
| API server | Railway | Push to `main` or `develop` |
| ARQ worker | Railway | Push to `main` or `develop` |
| Web app | Vercel | Push to `main` or `develop` |
| iOS + Android | EAS Build | Push to `main` touching `apps/mobile/` |

CI runs on every push and PR — lint + 231 tests + web build + mobile typecheck.
Automatic deploy to staging on `develop`, production on `main`.

---

## GitHub Secrets Required

See [`.github/SECRETS.md`](.github/SECRETS.md) for the full list. Quick summary:

```
RAILWAY_TOKEN
VERCEL_TOKEN + VERCEL_ORG_ID + VERCEL_PROJECT_ID
VITE_CLERK_PUBLISHABLE_KEY
VITE_POSTHOG_KEY
EXPO_TOKEN
```

---

## Atlas Vector Search Setup

Requires manual configuration in the Atlas UI. See [`docs/atlas-vector-search-setup.md`](docs/atlas-vector-search-setup.md).

**TL;DR:** Create an index named `note_embeddings_index` on the `notes` collection, field `embeddings`, 1536 dimensions, cosine similarity. Requires M10+ cluster tier.

---

## Architecture Decisions

| Decision | Rationale |
|---|---|
| ARQ over Celery | Async-native, lighter, fits FastAPI perfectly |
| Beanie ODM | Type-safe MongoDB without SQL ORM complexity |
| Atlas Vector Search | Keeps all data in one place; no separate Pinecone service |
| Clerk over Auth0 | Best Expo React Native support, cleanest FastAPI JWT integration |
| Cloudflare R2 | Zero egress fees for thumbnail CDN serving |
| Fernet for Notion tokens | Symmetric encryption; keys derived from Clerk secret via PBKDF2 |
| @dnd-kit for DnD | Accessible, pointer + touch + keyboard, works with React 18 |
| @react-pdf/renderer | Client-side PDF generation, no server round-trip |

---

## Build Phases Completed

| Phase | Weeks | Scope | Status |
|---|---|---|---|
| 01 | 1–2 | Foundation & monorepo | ✅ |
| 02 | 3–4 | Data models + 231 tests | ✅ |
| 03 | 5–7 | AI processing pipeline | ✅ |
| 04 | 8–10 | Web app — core product | ✅ |
| 05 | 11–12 | Auth, billing & deployment | ✅ |
| 06 | 13–14 | Mobile iOS & Android | ✅ |

---

## Forked from ReelRoutes

ReelMind is built on the [ReelRoutes](https://github.com/siddhu6064/ReelRoutes) monorepo (~55% reuse).
Platform adapters, Whisper, WebSocket, ARQ worker, Clerk auth, deployment config — all copied directly.
Only the note data model, note-generation prompts, and note-centric UI are new.

---

## Contributing

1. Branch from `develop`: `git checkout -b feat/your-feature`
2. Write tests for new behaviour
3. `pnpm lint` + `poetry run ruff check .` must pass cleanly
4. `poetry run pytest tests/ -v --cov=app --cov-fail-under=80`
5. Open a PR against `develop` — CI runs automatically

---

## License

Private — Reel Suite Team. All rights reserved.
# ReelMind
