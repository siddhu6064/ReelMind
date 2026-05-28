/**
 * Offline note cache using AsyncStorage.
 * Stores the last 50 complete notes so the library is readable without internet.
 * Sync queue stores pending imports to retry on reconnect.
 */
import AsyncStorage from '@react-native-async-storage/async-storage'
import type { Note, NoteListItem } from '@reelmind/shared'

const CACHE_KEY = 'reelmind:notes:v1'
const SYNC_QUEUE_KEY = 'reelmind:sync_queue:v1'
const MAX_CACHED = 50

// ── Note cache ────────────────────────────────────────────────────────────────

export async function cacheNotes(notes: NoteListItem[]): Promise<void> {
  try {
    const toCache = notes.slice(0, MAX_CACHED)
    await AsyncStorage.setItem(CACHE_KEY, JSON.stringify({
      notes: toCache,
      cachedAt: new Date().toISOString(),
    }))
  } catch (e) {
    console.warn('Failed to cache notes:', e)
  }
}

export async function getCachedNotes(): Promise<{ notes: NoteListItem[]; cachedAt: string } | null> {
  try {
    const raw = await AsyncStorage.getItem(CACHE_KEY)
    if (!raw) return null
    return JSON.parse(raw)
  } catch {
    return null
  }
}

export async function addNoteToCache(note: Note): Promise<void> {
  try {
    const cached = await getCachedNotes()
    const existing = cached?.notes ?? []
    // Remove if already present, then prepend
    const filtered = existing.filter((n) => n.id !== note.id)
    const updated: NoteListItem[] = [
      {
        id: note.id,
        title: note.title,
        tldr: note.tldr,
        platform: note.platform,
        thumbnail_url: note.thumbnail_url,
        tags: note.tags,
        status: note.status,
        duration_formatted: note.duration_formatted,
        source_url: note.source_url,
        created_at: note.created_at,
      },
      ...filtered,
    ]
    await cacheNotes(updated.slice(0, MAX_CACHED))
  } catch (e) {
    console.warn('Failed to add note to cache:', e)
  }
}

export async function removeNoteFromCache(noteId: string): Promise<void> {
  try {
    const cached = await getCachedNotes()
    if (!cached) return
    const updated = cached.notes.filter((n) => n.id !== noteId)
    await cacheNotes(updated)
  } catch {}
}

export async function clearNoteCache(): Promise<void> {
  try {
    await AsyncStorage.removeItem(CACHE_KEY)
  } catch {}
}

// ── Sync queue ─────────────────────────────────────────────────────────────────

export interface QueuedImport {
  id: string
  url: string
  queuedAt: string
}

export async function enqueueImport(url: string): Promise<QueuedImport> {
  const item: QueuedImport = {
    id: `q_${Date.now()}`,
    url,
    queuedAt: new Date().toISOString(),
  }
  try {
    const raw = await AsyncStorage.getItem(SYNC_QUEUE_KEY)
    const queue: QueuedImport[] = raw ? JSON.parse(raw) : []
    queue.push(item)
    await AsyncStorage.setItem(SYNC_QUEUE_KEY, JSON.stringify(queue))
  } catch {}
  return item
}

export async function getQueue(): Promise<QueuedImport[]> {
  try {
    const raw = await AsyncStorage.getItem(SYNC_QUEUE_KEY)
    return raw ? JSON.parse(raw) : []
  } catch {
    return []
  }
}

export async function dequeueImport(id: string): Promise<void> {
  try {
    const raw = await AsyncStorage.getItem(SYNC_QUEUE_KEY)
    const queue: QueuedImport[] = raw ? JSON.parse(raw) : []
    await AsyncStorage.setItem(
      SYNC_QUEUE_KEY,
      JSON.stringify(queue.filter((q) => q.id !== id))
    )
  } catch {}
}

export async function clearQueue(): Promise<void> {
  try {
    await AsyncStorage.removeItem(SYNC_QUEUE_KEY)
  } catch {}
}
