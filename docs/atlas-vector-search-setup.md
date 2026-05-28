# Atlas Vector Search — Setup Guide

ReelMind uses MongoDB Atlas Vector Search to power semantic note search
and related-note discovery. This must be configured manually in the Atlas
UI — Beanie does not create vector search indexes automatically.

---

## Prerequisites

- MongoDB Atlas cluster **M10 or higher** (Vector Search is not available on M0/M2/M5 free tiers)
- Atlas cluster has the `reelmind` database with a `notes` collection
  (the collection is created automatically when the first note is inserted)

---

## Step 1 — Create the Vector Search Index

1. Log into [cloud.mongodb.com](https://cloud.mongodb.com)
2. Select your **ReelMind** project and cluster
3. Click the **Atlas Search** tab (not "Indexes")
4. Click **Create Search Index**
5. Select **JSON Editor** (not the Visual Editor)
6. Set the following:
   - **Database**: `reelmind`
   - **Collection**: `notes`
   - **Index Name**: `note_embeddings_index`
7. Paste this JSON definition:

```json
{
  "mappings": {
    "dynamic": false,
    "fields": {
      "embeddings": {
        "dimensions": 1536,
        "similarity": "cosine",
        "type": "knnVector"
      },
      "owner_id": {
        "type": "string"
      },
      "tags": {
        "type": "string"
      },
      "platform": {
        "type": "string"
      },
      "status": {
        "type": "string"
      }
    }
  }
}
```

8. Click **Create Search Index**
9. Wait for the index to build (typically 1–5 minutes)

---

## Step 2 — Verify the Index

Once built, the index status should show **Active**. You can verify
with a test query in the Atlas Data Explorer or via the API:

```python
# In a Python shell with the venv activated:
import asyncio
from app.database import connect_db
from app.services.semantic_search import search_notes_by_embedding

async def test():
    await connect_db()
    # Generate a dummy 1536-dim vector
    dummy_vector = [0.01] * 1536
    results = await search_notes_by_embedding(
        owner_id="any_user_id",
        query_vector=dummy_vector,
        top_k=5,
    )
    print(f"Vector search returned {len(results)} results")

asyncio.run(test())
```

---

## Step 3 — Standard Database Indexes

These are created automatically by Beanie on startup via `Settings.indexes`
in each document class. No manual action needed.

| Collection  | Index                              | Purpose                    |
|-------------|-------------------------------------|----------------------------|
| `notes`     | `(owner_id, created_at DESC)`       | Library queries            |
| `notes`     | `(owner_id, tags)`                  | Tag filtering              |
| `notes`     | `(owner_id, status)`                | Job polling                |
| `notes`     | `(owner_id, platform)`              | Platform filtering         |
| `collections` | `(owner_id, created_at DESC)`     | Collection list            |
| `collections` | `(owner_id, name)`                | Name search                |
| `collections` | `note_ids`                        | Membership queries         |
| `users`     | `clerk_id` (unique)                 | Auth lookup                |
| `users`     | `email` (unique)                    | Login lookup               |
| `users`     | `stripe_customer_id`                | Billing webhook            |
| `jobs`      | `(owner_id, status)`                | Pending job queries        |
| `jobs`      | `note_id` (unique)                  | Job-by-note lookup         |

---

## Step 4 — TTL Index (Job Cleanup)

Create this TTL index in the Atlas UI to automatically purge completed
jobs after 7 days:

1. Atlas → your cluster → **Collections** → `reelmind.jobs`
2. **Indexes** tab → **Create Index**
3. Field: `completed_at`, Type: `1` (ascending)
4. Options: `expireAfterSeconds: 604800` (7 days)

---

## How Vector Search is Used

### Semantic Note Search
When a user types a query in the search bar, the query text is embedded
using `text-embedding-3-small` and compared against all note embeddings
owned by that user.

```
Query text
    ↓
OpenAI text-embedding-3-small (1536-dim vector)
    ↓
Atlas $vectorSearch pipeline
    ↓
Top-K most similar notes (cosine similarity)
    ↓
Filter by owner_id (pre-filter)
```

### Related Notes Discovery
After a note is processed, the embedding is used to find the top-5
most similar notes already in the user's library.

### Library Chat RAG
For library-wide AI chat (Pro tier), the user's query is embedded and
used to retrieve the top-5 most relevant note summaries as context
for GPT-4o.

---

## Minimum Similarity Threshold

The semantic search service uses a minimum cosine similarity score of
`0.72` to filter out irrelevant results. This is configurable in
`apps/api/app/services/semantic_search.py` via `MIN_SIMILARITY_SCORE`.

---

## Troubleshooting

| Symptom | Likely cause | Fix |
|---------|-------------|-----|
| `$vectorSearch stage not supported` | Cluster tier < M10 | Upgrade to M10+ |
| Index shows "Building" for > 30 min | Large existing collection | Wait; normal for large datasets |
| Zero semantic search results | Notes have no embeddings yet | Embeddings are generated post-Phase 3 |
| Wrong number of dimensions error | Index set to wrong dims | Delete index, re-create with `dimensions: 1536` |
