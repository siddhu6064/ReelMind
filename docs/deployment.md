# Deployment Guide

ReelMind deploys to three services:
- **Railway** — FastAPI API server + ARQ worker
- **Vercel** — React web app
- **EAS** — Expo mobile apps (Phase 6)

---

## 1. MongoDB Atlas Setup

1. Create cluster (M10 minimum for Vector Search)
2. Create database user with `readWrite` on `reelmind` database
3. Allowlist Railway IP ranges (or use `0.0.0.0/0` temporarily, then lock down)
4. Enable Vector Search — see `docs/atlas-vector-search-setup.md`
5. Copy connection string → `MONGODB_URL`

---

## 2. Redis (Railway)

1. In your Railway project, click **+ New** → **Database** → **Redis**
2. Copy `REDIS_URL` from the Railway Redis service Variables tab

---

## 3. Cloudflare R2

```bash
# Create bucket
wrangler r2 bucket create reelmind-thumbnails

# Enable public access (CDN)
# Settings → R2 → Bucket → Settings → Public Access → Allow
# Copy the public URL → CLOUDFLARE_R2_PUBLIC_URL
```

---

## 4. Clerk Auth

1. Create production instance at `dashboard.clerk.com`
2. Enable Google OAuth provider
3. Copy **Publishable key** → `CLERK_PUBLISHABLE_KEY` (web + mobile)
4. Copy **Secret key** → `CLERK_SECRET_KEY` (API)
5. Add webhook endpoint:
   - URL: `https://api.reelmind.app/api/v1/billing/clerk`
   - Events: `user.created`, `user.deleted`
   - Copy signing secret → `CLERK_WEBHOOK_SECRET`
6. Add allowed redirect URLs for production domain

---

## 5. Stripe

1. Create products in Stripe Dashboard:
   - Product: "ReelMind Pro"
   - Price: $9.99/month recurring
   - Copy Price ID → `STRIPE_PRO_PRICE_ID`
2. Copy **Secret key** (live mode) → `STRIPE_SECRET_KEY`
3. Add webhook endpoint:
   - URL: `https://api.reelmind.app/api/v1/billing/webhook`
   - Events: `checkout.session.completed`, `customer.subscription.deleted`, `customer.subscription.updated`, `invoice.payment_failed`
   - Copy signing secret → `STRIPE_WEBHOOK_SECRET`
4. Configure Customer Portal:
   - Stripe Dashboard → Billing → Customer portal
   - Enable subscription cancellation
   - Set return URL: `https://app.reelmind.app/settings`

---

## 6. OpenAI

1. Create API key at `platform.openai.com`
2. Set spend limits: Alert at $50/day, hard limit at $200/day
3. Copy key → `OPENAI_API_KEY`

---

## 7. Sentry

1. Create two projects at `sentry.io`:
   - `reelmind-api` (Python/FastAPI)
   - `reelmind-mobile` (React Native/Expo)
2. Copy DSNs to respective env vars

---

## 8. Railway Deployment (API + Worker)

### First deploy

```bash
# Install Railway CLI
npm install -g @railway/cli

# Login and link
railway login
railway link

# Create environment groups
railway variables set MONGODB_URL="..."
railway variables set REDIS_URL="${{Redis.REDIS_URL}}"
railway variables set CLERK_SECRET_KEY="..."
railway variables set OPENAI_API_KEY="..."
# ... set all other variables from .env.example

# Deploy
railway up
```

### Services in Railway

Create **two services** from the same repo:

**API service:**
```toml
# railway.toml (root)
[build]
builder = "nixpacks"

[deploy]
startCommand = "uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 2"
healthcheckPath = "/health"
```

**Worker service:**
```toml
# railway.toml (worker)
[deploy]
startCommand = "arq app.workers.job_worker.WorkerSettings"
```

Both services share the same env group. Set `PORT` to `8000` for the API service.

### Custom domain

1. Railway → API service → Settings → Custom Domain
2. Add `api.reelmind.app`
3. Point DNS CNAME to Railway's provided hostname
4. Railway provisions SSL automatically

---

## 9. Vercel Deployment (Web)

```bash
# Install Vercel CLI
npm install -g vercel

# First deploy from apps/web
cd apps/web
vercel

# Set environment variables
vercel env add VITE_API_URL production
vercel env add VITE_WS_URL production
vercel env add VITE_CLERK_PUBLISHABLE_KEY production
vercel env add VITE_POSTHOG_KEY production
vercel env add VITE_POSTHOG_HOST production
```

### Environment variable values

```
VITE_API_URL=https://api.reelmind.app
VITE_WS_URL=wss://api.reelmind.app
VITE_CLERK_PUBLISHABLE_KEY=pk_live_...
```

### Custom domain

1. Vercel → Project → Settings → Domains
2. Add `app.reelmind.app`
3. Update DNS with Vercel's nameservers

---

## 10. Staging Environment

Create a second Railway project (`reelmind-staging`) with:
- Separate MongoDB database (`reelmind_staging`)
- Same Redis (or separate)
- Clerk **development** instance
- Stripe **test** keys
- Domain: `staging.api.reelmind.app`

```bash
# Deploy to staging branch
railway environment staging
railway up
```

---

## 11. Post-Deploy Verification

Run the production smoke test:

```bash
# 1. Sign up with a new account at app.reelmind.app
# 2. Import a YouTube URL
# 3. Verify processing completes in < 60s
# 4. Check note detail with all fields
# 5. Try AI chat on a note
# 6. Export note as Markdown
# 7. Test upgrade flow with Stripe test card: 4242 4242 4242 4242

# Check API health
curl https://api.reelmind.app/health
curl https://api.reelmind.app/health/ready

# Verify worker is processing
railway logs --service worker
```

---

## 12. Rollback Procedure

If a deploy breaks production:

```bash
# Railway — redeploy previous build
railway rollback

# Vercel — instant rollback
vercel rollback

# Target: < 15 minutes from alert to rollback completion
```

Document every deploy in `CHANGELOG.md` with the deployed commit SHA.

---

## Environment Groups (Railway)

Store secrets in Railway env groups, not per-service:

| Group | Services |
|---|---|
| `reelmind-shared` | API + Worker |
| `reelmind-api-only` | API only |

Never commit secrets. Rotate keys immediately if any are exposed.
