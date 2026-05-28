import axios, { type AxiosError } from 'axios'
import type {
  Collection,
  ImportResponse,
  Job,
  Note,
  NoteListResponse,
  RelatedNote,
  SearchResult,
  User,
} from '@reelmind/shared'

const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export const api = axios.create({
  baseURL: `${BASE_URL}/api/v1`,
  timeout: 30_000,
  headers: { 'Content-Type': 'application/json' },
})

// ── Auth interceptor — inject Clerk JWT on every request ──────────────────────
let _getToken: (() => Promise<string | null>) | null = null

export function setTokenGetter(fn: () => Promise<string | null>) {
  _getToken = fn
}

api.interceptors.request.use(async (config) => {
  if (_getToken) {
    const token = await _getToken()
    if (token) config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// ── Response error normalizer ─────────────────────────────────────────────────
api.interceptors.response.use(
  (r) => r,
  (error: AxiosError<{ message?: string; code?: string }>) => {
    const msg = error.response?.data?.message || error.message || 'Request failed'
    return Promise.reject(new Error(msg))
  }
)

// ── Notes API ─────────────────────────────────────────────────────────────────
export const notesApi = {
  import: (url: string) =>
    api.post<ImportResponse>('/notes/import', { url }).then((r) => r.data),

  list: (params?: {
    page?: number
    page_size?: number
    platform?: string
    tag?: string
    sort?: 'newest' | 'oldest' | 'title'
  }) => api.get<NoteListResponse>('/notes', { params }).then((r) => r.data),

  get: (id: string) =>
    api.get<Note>(`/notes/${id}`).then((r) => r.data),

  update: (id: string, data: Partial<{ title: string; tldr: string; user_notes: string; tags: string[] }>) =>
    api.patch<Note>(`/notes/${id}`, data).then((r) => r.data),

  delete: (id: string) =>
    api.delete(`/notes/${id}`),

  semanticSearch: (q: string, top_k = 10) =>
    api.get<{ results: SearchResult[]; total: number; query: string }>(
      '/notes/search/semantic', { params: { q, top_k } }
    ).then((r) => r.data),

  keywordSearch: (q: string) =>
    api.get<{ results: SearchResult[]; total: number; query: string }>(
      '/notes/search/keyword', { params: { q } }
    ).then((r) => r.data),

  related: (id: string) =>
    api.get<{ related: RelatedNote[] }>(`/notes/${id}/related`).then((r) => r.data),

  pushToNotion: (id: string, parentPageId?: string) =>
    api.post(`/notion/export/${id}`, { parent_page_id: parentPageId ?? null }).then((r) => r.data),

  exportMarkdown: (id: string) =>
    api.get(`/notes/${id}/export/markdown`, { responseType: 'blob' }).then((r) => r.data as Blob),
}

// ── Collections API ───────────────────────────────────────────────────────────
export const collectionsApi = {
  list: () =>
    api.get<{ collections: Collection[] }>('/collections').then((r) => r.data),

  get: (id: string) =>
    api.get<Collection>(`/collections/${id}`).then((r) => r.data),

  create: (data: { name: string; description?: string; emoji?: string }) =>
    api.post<Collection>('/collections', data).then((r) => r.data),

  update: (id: string, data: Partial<{ name: string; description: string; emoji: string }>) =>
    api.patch<Collection>(`/collections/${id}`, data).then((r) => r.data),

  delete: (id: string) =>
    api.delete(`/collections/${id}`),

  addNote: (collectionId: string, noteId: string) =>
    api.post(`/collections/${collectionId}/notes`, { note_id: noteId }).then((r) => r.data),

  removeNote: (collectionId: string, noteId: string) =>
    api.delete(`/collections/${collectionId}/notes/${noteId}`).then((r) => r.data),
}

// ── Chat API (streaming SSE) ──────────────────────────────────────────────────
export const chatApi = {
  streamNoteChat: async (
    noteId: string,
    message: string,
    history: Array<{ role: string; content: string }>,
    onToken: (token: string) => void,
    signal?: AbortSignal
  ) => {
    const token = _getToken ? await _getToken() : null
    const response = await fetch(`${BASE_URL}/api/v1/chat/note/${noteId}`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ message, history }),
      signal,
    })

    if (!response.ok || !response.body) throw new Error('Chat request failed')

    const reader = response.body.getReader()
    const decoder = new TextDecoder()

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      const chunk = decoder.decode(value, { stream: true })
      for (const line of chunk.split('\n')) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6).trim()
          if (data === '[DONE]') return
          try {
            const parsed = JSON.parse(data)
            if (parsed.token) onToken(parsed.token)
          } catch {}
        }
      }
    }
  },

  streamLibraryChat: async (
    message: string,
    history: Array<{ role: string; content: string }>,
    onToken: (token: string) => void,
    signal?: AbortSignal
  ) => {
    const token = _getToken ? await _getToken() : null
    const response = await fetch(`${BASE_URL}/api/v1/chat/library`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ message, history }),
      signal,
    })

    if (!response.ok || !response.body) throw new Error('Library chat failed')
    const reader = response.body.getReader()
    const decoder = new TextDecoder()

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      const chunk = decoder.decode(value, { stream: true })
      for (const line of chunk.split('\n')) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6).trim()
          if (data === '[DONE]') return
          try {
            const parsed = JSON.parse(data)
            if (parsed.token) onToken(parsed.token)
          } catch {}
        }
      }
    }
  },
}

// ── Jobs API ──────────────────────────────────────────────────────────────────
export const jobsApi = {
  get: (id: string) =>
    api.get<Job>(`/jobs/${id}`).then((r) => r.data),
}

// ── Users API ─────────────────────────────────────────────────────────────────
export const usersApi = {
  me: () => api.get<User>('/users/me').then((r) => r.data),
  update: (data: Partial<{ first_name: string; last_name: string }>) =>
    api.patch<User>('/users/me', data).then((r) => r.data),
}
