import axios from 'axios'
import type {
  ImportResponse,
  Note,
  NoteListItem,
  NoteListResponse,
  Collection,
  Job,
  User,
} from '@reelmind/shared'

const BASE_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000'

export const api = axios.create({
  baseURL: `${BASE_URL}/api/v1`,
  timeout: 30_000,
  headers: { 'Content-Type': 'application/json' },
})

let _getToken: (() => Promise<string | null>) | null = null

export function setMobileTokenGetter(fn: () => Promise<string | null>) {
  _getToken = fn
}

api.interceptors.request.use(async (config) => {
  if (_getToken) {
    const token = await _getToken()
    if (token) config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (r) => r,
  (error) => {
    const msg = error.response?.data?.message || error.message || 'Request failed'
    return Promise.reject(new Error(msg))
  }
)

// ── Notes ─────────────────────────────────────────────────────────────────────

export const notesApi = {
  import: (url: string) =>
    api.post<ImportResponse>('/notes/import', { url }).then((r) => r.data),

  list: (params?: { page?: number; page_size?: number; sort?: string }) =>
    api.get<NoteListResponse>('/notes', { params }).then((r) => r.data),

  get: (id: string) =>
    api.get<Note>(`/notes/${id}`).then((r) => r.data),

  update: (id: string, data: Partial<Note>) =>
    api.patch<Note>(`/notes/${id}`, data).then((r) => r.data),

  delete: (id: string) => api.delete(`/notes/${id}`),

  keywordSearch: (q: string) =>
    api.get<{ results: NoteListItem[]; total: number; query: string }>(
      '/notes/search/keyword', { params: { q } }
    ).then((r) => r.data),
}

// ── Collections ────────────────────────────────────────────────────────────────

export const collectionsApi = {
  list: () =>
    api.get<{ collections: Collection[] }>('/collections').then((r) => r.data),

  create: (data: { name: string }) =>
    api.post<Collection>('/collections', data).then((r) => r.data),

  get: (id: string) =>
    api.get<Collection>(`/collections/${id}`).then((r) => r.data),

  delete: (id: string) => api.delete(`/collections/${id}`),

  addNote: (collectionId: string, noteId: string) =>
    api.post(`/collections/${collectionId}/notes/${noteId}`).then((r) => r.data),

  removeNote: (collectionId: string, noteId: string) =>
    api.delete(`/collections/${collectionId}/notes/${noteId}`).then((r) => r.data),
}

// ── Users ─────────────────────────────────────────────────────────────────────

export const usersApi = {
  me: () => api.get<User>('/users/me').then((r) => r.data),

  registerPushToken: (token: string) =>
    api.post('/users/me/push-token', { token }).then((r) => r.data),
}

// ── Jobs ──────────────────────────────────────────────────────────────────────

export const jobsApi = {
  get: (id: string) => api.get<Job>(`/jobs/${id}`).then((r) => r.data),
}

// ── Chat (streaming) ──────────────────────────────────────────────────────────

export async function streamNoteChat(
  noteId: string,
  message: string,
  history: Array<{ role: string; content: string }>,
  onToken: (token: string) => void,
  signal?: AbortSignal
) {
  const token = _getToken ? await _getToken() : null
  const resp = await fetch(`${BASE_URL}/api/v1/chat/note/${noteId}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ message, history }),
    signal,
  })

  if (!resp.ok || !resp.body) throw new Error('Chat request failed')
  const reader = resp.body.getReader()
  const decoder = new TextDecoder()

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    const chunk = decoder.decode(value, { stream: true })
    for (const line of chunk.split('\n')) {
      if (!line.startsWith('data: ')) continue
      const data = line.slice(6).trim()
      if (data === '[DONE]') return
      try { const p = JSON.parse(data); if (p.token) onToken(p.token) } catch {}
    }
  }
}
