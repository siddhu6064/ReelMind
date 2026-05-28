/**
 * PostHog analytics for mobile — matches web event names exactly
 * so both platforms feed the same PostHog funnels.
 *
 * All calls are fire-and-forget; errors never reach the user.
 * Uses the PostHog REST API directly (no native SDK needed for Expo).
 */

const POSTHOG_KEY  = process.env.EXPO_PUBLIC_POSTHOG_KEY  ?? ''
const POSTHOG_HOST = process.env.EXPO_PUBLIC_POSTHOG_HOST ?? 'https://app.posthog.com'

let _distinctId = 'anonymous'

export function identifyUser(clerkId: string, properties?: Record<string, unknown>) {
  _distinctId = clerkId
  _capture('$identify', { $set: { platform: 'mobile', ...properties } })
}

export function resetAnalytics() {
  _distinctId = 'anonymous'
}

export const track = {
  noteImportStarted: (platform: string) =>
    _capture('note_import_started', { platform, source: 'mobile' }),

  noteCreated: (platform: string, processingMs: number) =>
    _capture('note_created', { platform, processing_ms: processingMs, source: 'mobile' }),

  noteOpened: (noteId: string, platform: string) =>
    _capture('note_opened', { note_id: noteId, platform, source: 'mobile' }),

  noteDeleted: (platform: string) =>
    _capture('note_deleted', { platform, source: 'mobile' }),

  noteEdited: (field: 'title' | 'tldr' | 'tags' | 'user_notes') =>
    _capture('note_edited', { field, source: 'mobile' }),

  chatMessage: (mode: 'note' | 'library') =>
    _capture('chat_message', { mode, source: 'mobile' }),

  exportTriggered: (format: 'markdown' | 'notion' | 'share') =>
    _capture('export_triggered', { format, source: 'mobile' }),

  searchPerformed: (mode: 'semantic' | 'keyword', hasResults: boolean) =>
    _capture('search_performed', { mode, has_results: hasResults, source: 'mobile' }),

  collectionCreated: () =>
    _capture('collection_created', { source: 'mobile' }),

  upgradeClicked: (source: 'import' | 'settings' | 'chat' | 'prompt') =>
    _capture('upgrade_clicked', { source, platform: 'mobile' }),

  shareExtensionUsed: (platform: string) =>
    _capture('share_extension_used', { platform }),

  timestampClicked: (platform: string) =>
    _capture('timestamp_clicked', { platform, source: 'mobile' }),

  screenViewed: (screen: string) =>
    _capture('$screen', { $screen_name: screen, source: 'mobile' }),
}

function _capture(event: string, properties?: Record<string, unknown>) {
  if (!POSTHOG_KEY) return
  try {
    fetch(`${POSTHOG_HOST}/capture/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        api_key: POSTHOG_KEY,
        event,
        distinct_id: _distinctId,
        properties: { ...properties, $lib: 'reelmind-mobile' },
        timestamp: new Date().toISOString(),
      }),
    }).catch(() => {})
  } catch {}
}
