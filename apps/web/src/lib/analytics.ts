/**
 * PostHog analytics — wraps posthog-js with typed event names.
 * All tracking calls are fire-and-forget; errors never surface to users.
 */
import posthog from 'posthog-js'

const POSTHOG_KEY  = import.meta.env.VITE_POSTHOG_KEY  || ''
const POSTHOG_HOST = import.meta.env.VITE_POSTHOG_HOST || 'https://app.posthog.com'

export function initAnalytics() {
  if (!POSTHOG_KEY) return
  posthog.init(POSTHOG_KEY, {
    api_host: POSTHOG_HOST,
    capture_pageview: true,
    autocapture: false,
    persistence: 'localStorage',
  })
}

export function identifyUser(clerkId: string, properties?: Record<string, unknown>) {
  try {
    posthog.identify(clerkId, properties)
  } catch {}
}

export function resetAnalytics() {
  try { posthog.reset() } catch {}
}

// ── Typed event helpers ────────────────────────────────────────────────────────

export const track = {
  noteImportStarted: (platform: string) =>
    _capture('note_import_started', { platform }),

  noteCreated: (platform: string, processingMs: number) =>
    _capture('note_created', { platform, processing_ms: processingMs }),

  noteOpened: (noteId: string, platform: string) =>
    _capture('note_opened', { note_id: noteId, platform }),

  noteDeleted: (platform: string) =>
    _capture('note_deleted', { platform }),

  noteEdited: (field: 'title' | 'tldr' | 'tags' | 'user_notes') =>
    _capture('note_edited', { field }),

  chatMessage: (mode: 'note' | 'library') =>
    _capture('chat_message', { mode }),

  exportTriggered: (format: 'markdown' | 'notion') =>
    _capture('export_triggered', { format }),

  searchPerformed: (mode: 'semantic' | 'keyword', hasResults: boolean) =>
    _capture('search_performed', { mode, has_results: hasResults }),

  collectionCreated: () =>
    _capture('collection_created'),

  upgradeClicked: (source: 'import' | 'settings' | 'chat' | 'prompt') =>
    _capture('upgrade_clicked', { source }),

  upgradeCompleted: () =>
    _capture('upgrade_completed'),

  timestampClicked: (platform: string) =>
    _capture('timestamp_clicked', { platform }),
}

function _capture(event: string, properties?: Record<string, unknown>) {
  try {
    posthog.capture(event, properties)
  } catch {}
}
