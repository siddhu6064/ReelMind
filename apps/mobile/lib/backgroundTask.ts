/**
 * Background task registration for Android.
 * Uses expo-background-fetch + expo-task-manager which compiles to
 * WorkManager on Android and BGAppRefreshTask on iOS.
 *
 * Purpose: sync pending note imports when app is backgrounded.
 * The share intent queues jobs immediately, but if the app was killed
 * before WebSocket confirmed completion, this task checks and notifies.
 */
import * as BackgroundFetch from 'expo-background-fetch'
import * as TaskManager from 'expo-task-manager'
import * as Notifications from 'expo-notifications'
import { getQueue, dequeueImport } from './storage'
import { notesApi } from './api'

const TASK_NAME = 'reelmind-sync-pending-notes'

// ── Task definition ───────────────────────────────────────────────────────────

TaskManager.defineTask(TASK_NAME, async () => {
  try {
    const queue = await getQueue()
    if (queue.length === 0) return BackgroundFetch.BackgroundFetchResult.NoData

    let completed = 0
    for (const item of queue) {
      try {
        // Check if note is already done (was processed while app was in bg)
        const notes = await notesApi.list({ page: 1, page_size: 1 })
        const recent = notes.notes[0]
        if (recent && recent.status === 'complete') {
          await dequeueImport(item.id)
          completed++
          // Send a local notification
          await Notifications.scheduleNotificationAsync({
            content: {
              title: 'Note ready! 📝',
              body: recent.title || 'Your note has been generated.',
              data: { note_id: recent.id, type: 'note_ready' },
            },
            trigger: null, // fire immediately
          })
        }
      } catch {
        // Silently continue — bg tasks must never crash
      }
    }

    return completed > 0
      ? BackgroundFetch.BackgroundFetchResult.NewData
      : BackgroundFetch.BackgroundFetchResult.NoData
  } catch {
    return BackgroundFetch.BackgroundFetchResult.Failed
  }
})

// ── Registration ──────────────────────────────────────────────────────────────

export async function registerBackgroundSync(): Promise<void> {
  try {
    const status = await BackgroundFetch.getStatusAsync()
    if (
      status === BackgroundFetch.BackgroundFetchStatus.Restricted ||
      status === BackgroundFetch.BackgroundFetchStatus.Denied
    ) {
      console.warn('Background fetch is restricted or denied')
      return
    }

    const isRegistered = await TaskManager.isTaskRegisteredAsync(TASK_NAME)
    if (isRegistered) return

    await BackgroundFetch.registerTaskAsync(TASK_NAME, {
      minimumInterval: 15 * 60,   // 15 minutes minimum (system may space these further)
      stopOnTerminate: false,      // continue after app killed (Android)
      startOnBoot: true,           // restart on device reboot (Android)
    })
  } catch (e) {
    // Non-fatal — bg sync is best-effort
    console.warn('Failed to register background sync:', e)
  }
}

export async function unregisterBackgroundSync(): Promise<void> {
  try {
    const isRegistered = await TaskManager.isTaskRegisteredAsync(TASK_NAME)
    if (isRegistered) await BackgroundFetch.unregisterTaskAsync(TASK_NAME)
  } catch {}
}
