# App Store & Play Store Submission Guide

This guide covers everything needed to submit ReelMind to both app stores,
pass review, and launch publicly.

---

## Prerequisites

Before submitting, verify these are complete from the Phase 6 production checklist:

- [ ] TestFlight build tested on physical iPhone (iOS 16+)
- [ ] Play internal track tested on physical Android (Android 12+)
- [ ] Share Extension tested from YouTube, Instagram, TikTok, Safari, Chrome on iOS 17+
- [ ] Android intent filter tested from YouTube, Instagram, TikTok on Android 12+
- [ ] Push notifications working (note_ready event)
- [ ] All P0 bugs resolved
- [ ] Privacy Policy live at `https://reelmind.app/privacy`
- [ ] EAS project ID set in `app.json` → `extra.eas.projectId`

---

## iOS — App Store Connect

### 1. Build for production

```bash
cd apps/mobile

# Increment version in app.json if needed
# "version": "1.0.0", "ios": { "buildNumber": "1" }

eas build --profile production --platform ios
```

EAS will:
- Run `expo prebuild` to generate native iOS code
- Sign with your distribution certificate
- Upload to App Store Connect automatically

### 2. App Store Connect setup

Go to [appstoreconnect.apple.com](https://appstoreconnect.apple.com):

**App Information:**
- Name: `ReelMind — Video Notes & AI`
- Bundle ID: `app.reelmind.ios`
- Primary category: `Productivity`
- Secondary category: `Education`
- Age rating: `4+`
- Privacy policy URL: `https://reelmind.app/privacy`

**Pricing:** Free (with In-App Purchases for Pro)

### 3. In-App Purchase setup

1. App Store Connect → In-App Purchases → Create
2. Type: Auto-Renewable Subscription
3. Reference name: `ReelMind Pro Monthly`
4. Product ID: `app.reelmind.ios.pro.monthly`
5. Price: Tier 10 ($9.99 USD)
6. Subscription duration: 1 Month
7. Add subscription group: `ReelMind Pro`
8. Localizations: Add English (en-US) description

**Important:** Sync the App Store product ID to Stripe. The mobile app uses
Stripe for web billing and App Store In-App Purchase for iOS billing.
See Apple's guidelines on IAP — you MUST use IAP for subscriptions purchased on iOS.

### 4. App Store screenshots

Required sizes:
- **6.7"** — iPhone 15 Pro Max (1290 × 2796 px) — 3–10 screenshots
- **6.1"** — iPhone 15 (1179 × 2556 px) — 3–10 screenshots  
- **iPad Pro 12.9"** (2048 × 2732 px) — optional but recommended

Screenshot content (suggested sequence):
1. **Import screen** — "Share any video. Get notes in 60s."
2. **Processing animation** — live progress bar
3. **Note detail** — TL;DR + key points with timestamps
4. **Timestamp tap** — opens video at that exact moment
5. **AI Chat** — asking a question about a note
6. **Library** — grid of saved notes

Generate screenshots with Simulator or physical device. No browser chrome,
no placeholder text, no watermarks.

### 5. App description

```
Turn any video into structured, searchable knowledge — in under 60 seconds.

Share any YouTube, Instagram, TikTok, Twitter, or Facebook video to ReelMind
and instantly get:

📝 STRUCTURED NOTES
• TL;DR summary (2–4 sentences)
• Key points with timestamps — tap to jump to that exact moment in the video
• Quoted highlights from the speaker
• Action items you can actually implement

🤖 AI CHAT
Ask questions about any note or your entire library. ReelMind uses the video
content to give you accurate, grounded answers.

📚 SEARCHABLE LIBRARY
Find any note by topic — even if you forgot the video title. AI-powered
semantic search understands what you mean, not just what you type.

📤 EXPORT & SYNC
Export notes as Markdown. Push directly to Notion (Pro). Keep using your
knowledge, not just collecting it.

ReelMind Pro: unlimited notes, library-wide AI chat, Notion sync. $9.99/month.
```

### 6. Keywords (100 character limit)

```
video notes,AI summary,YouTube notes,TikTok notes,note taking,video learning,knowledge base
```

### 7. Review notes (important!)

Add a note to Apple reviewer:

```
Test account:
  Email: reviewer@reelmind.app
  Password: ReviewerTest2024!

To test the core feature:
1. Sign in with the test account above
2. Tap the Import tab
3. Paste this YouTube URL: https://www.youtube.com/watch?v=dQw4w9WgXcQ
4. Tap Import — note generates in ~30 seconds
5. Tap the note to see TL;DR, key points, timestamps, and AI chat

Share Extension:
1. Open YouTube app and find any video
2. Tap Share → ReelMind
3. App opens with processing progress

Note: AI processing requires an active internet connection.
Free tier: 10 notes/month. Pro: unlimited ($9.99/month).
```

### 8. Submit for review

```bash
eas submit --platform ios --profile production
# Or submit directly from App Store Connect after EAS uploads the build
```

Review typically takes 24–48 hours. Expedited review available for critical issues.

---

## Android — Google Play Console

### 1. Build for production

```bash
eas build --profile production --platform android
# Produces an .aab (Android App Bundle)
```

### 2. Play Console setup

Go to [play.google.com/console](https://play.google.com/console):

**Create app:**
- App name: `ReelMind — Video Notes & AI`
- Default language: English (United States)
- App type: App
- Free or paid: Free
- Package name: `app.reelmind.android`

**Store listing:**
- Short description (80 chars): `Turn any video into structured AI notes in 60 seconds.`
- Full description: (same as iOS, adapted for Play Store tone)
- Category: Productivity
- Email: `support@reelmind.app`
- Privacy Policy URL: `https://reelmind.app/privacy`

**Content rating:**
Complete the questionnaire:
- Does not contain violence, sexual content, or hate speech → Rating: Everyone

### 3. Screenshots (required)

- Phone screenshots: at least 2 (1080 × 1920 px recommended)
- 7-inch tablet: optional
- 10-inch tablet: optional
- Feature graphic: 1024 × 500 px (required for most placements)

### 4. Upload AAB and submit

```bash
eas submit --platform android --profile production
# Uses google-service-account.json for authentication
```

Or manually upload the `.aab` in Play Console → Production → Create new release.

**Rollout:** Start with 20% rollout, monitor crash rates for 24h, then 100%.

---

## Post-launch monitoring

### Week 1 checklist

- [ ] Monitor Sentry for new crash types
- [ ] Check TestFlight / Play crash-free sessions ≥ 99%
- [ ] Verify push notifications delivering (check Expo push receipts)
- [ ] Monitor processing times in PostHog
- [ ] Respond to initial reviews

### Key metrics to track

| Metric | Target | Where |
|---|---|---|
| App Store rating | ≥ 4.5 stars | App Store Connect |
| Crash-free sessions | ≥ 99% | Sentry |
| Share Extension opens | > 0/day | PostHog |
| Notes created from mobile | > 30% of all | PostHog |
| Day-7 retention | ≥ 60% | PostHog |

### Common rejection reasons and fixes

| Rejection | Fix |
|---|---|
| `4.2.2` — Minimum functionality | Ensure Share Extension actually works in demo |
| `5.1.1` — Privacy — Data Collection | Update Privacy Policy, add App Privacy in App Store Connect |
| `2.1` — App Completeness | Test all screens including empty states |
| `3.1.2` — In-App Purchase | Implement StoreKit for iOS Pro subscriptions |

---

## App Privacy (App Store)

In App Store Connect → App Privacy, declare:

| Data Type | Collected | Linked to User | Used for Tracking |
|---|---|---|---|
| Email address | Yes | Yes | No |
| User content (videos/notes) | Yes | Yes | No |
| Device ID (push tokens) | Yes | Yes | No |
| Usage data | Yes | Yes | No |

---

## EAS Update (OTA updates)

For JavaScript-only fixes (no native changes), use EAS Update:

```bash
# Fix a bug without going through App Store review
eas update --branch production --message "Fix: note detail crash on empty tags"
```

OTA updates are available within minutes to all users.
Cannot update native code (new permissions, new plugins) — those need a full store submission.
