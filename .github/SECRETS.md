# Required GitHub Secrets

Configure these in: Repository → Settings → Secrets and variables → Actions

## CI secrets (used in ci.yml)
These are dummy values for CI — the test suite uses mongomock, not real services.
No secrets needed for CI beyond what's hardcoded in the workflow.

## Deploy secrets (used in deploy.yml)

| Secret | Description |
|--------|-------------|
| `RAILWAY_TOKEN` | Railway API token — Dashboard → Account → Tokens |
| `VERCEL_TOKEN` | Vercel API token — vercel.com → Settings → Tokens |
| `VERCEL_ORG_ID` | From `vercel link` output or vercel.json |
| `VERCEL_PROJECT_ID` | From `vercel link` output |
| `VITE_CLERK_PUBLISHABLE_KEY` | Clerk publishable key (production instance) |
| `VITE_POSTHOG_KEY` | PostHog project API key |

## EAS Build secrets (used in eas-build.yml)

| Secret | Description |
|--------|-------------|
| `EXPO_TOKEN` | Expo account token — expo.dev → Account → Access tokens |

## Environment-level secrets

For staging vs production isolation, use GitHub Environments:
- Repository → Settings → Environments → Create `staging` and `production`
- Add environment-specific secrets (different Clerk keys, Stripe keys, etc.)
