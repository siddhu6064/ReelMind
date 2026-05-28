// ── Enums ─────────────────────────────────────────────────────────────────────

export type Platform = 'youtube' | 'instagram' | 'tiktok' | 'twitter' | 'facebook' | 'unknown'
export type NoteStatus = 'pending' | 'processing' | 'complete' | 'failed'
export type UserTier = 'free' | 'pro'
export type JobStatus = 'queued' | 'running' | 'done' | 'failed'

// ── Note sub-types ────────────────────────────────────────────────────────────

export interface KeyPoint {
  text: string
  timestamp: string        // MM:SS or HH:MM:SS
  timestamp_seconds: number
}

export interface Quote {
  text: string
  speaker: string | null
  timestamp: string | null
  timestamp_seconds: number | null
}

export interface ActionItem {
  text: string
  completed: boolean
}

export interface RawMetadata {
  original_title: string | null
  channel_name: string | null
  channel_url: string | null
  view_count: number | null
  like_count: number | null
  upload_date: string | null
  description: string | null
  tags: string[]
  language: string | null
  caption_source: string | null
}

// ── Documents ─────────────────────────────────────────────────────────────────

export interface Note {
  id: string
  owner_id: string
  source_url: string
  platform: Platform
  title: string
  thumbnail_url: string | null
  duration_seconds: number | null
  duration_formatted: string | null
  status: NoteStatus
  tldr: string
  key_points: KeyPoint[]
  quotes: Quote[]
  action_items: ActionItem[]
  tags: string[]
  user_notes: string
  raw_metadata: RawMetadata
  has_embeddings: boolean
  created_at: string
  updated_at: string
  processed_at: string | null
}

export interface NoteListItem {
  id: string
  title: string
  tldr: string
  platform: Platform
  thumbnail_url: string | null
  tags: string[]
  status: NoteStatus
  duration_formatted: string | null
  source_url: string
  created_at: string
}

export interface Collection {
  id: string
  owner_id: string
  name: string
  description: string
  note_ids: string[]
  cover_image_url: string | null
  emoji: string | null
  is_smart_collection: boolean
  smart_rules: {
    tags: string[]
    platforms: string[]
  }
  created_at: string
  updated_at: string
}

export interface User {
  id: string
  clerk_id: string
  email: string
  first_name: string
  last_name: string
  tier: UserTier
  notes_this_month: number
  subscription_ends_at: string | null
}

export interface Job {
  job_id: string
  note_id: string
  status: JobStatus
  current_stage: string
  retry_count: number
  error_log: string[]
  queued_at: string
  started_at: string | null
  completed_at: string | null
  duration_seconds: number | null
}

// ── API responses ─────────────────────────────────────────────────────────────

export interface ImportResponse {
  note_id: string
  job_id: string
  platform: Platform
  message: string
}

export interface NoteListResponse {
  notes: NoteListItem[]
  total: number
  page: number
  page_size: number
}

export interface SearchResult {
  note_id: string
  title: string
  tldr: string
  platform: Platform
  thumbnail_url: string | null
  tags: string[]
  score: number
}

export interface RelatedNote {
  note_id: string
  title: string
  tldr: string
  platform: Platform
  thumbnail_url: string | null
  score: number
}

// ── WebSocket events ──────────────────────────────────────────────────────────

export type WSEvent =
  | { type: 'connected'; owner_id: string }
  | { type: 'progress'; stage: string; job_id: string; note_id: string }
  | { type: 'note_ready'; note_id: string; job_id: string }
  | { type: 'error'; note_id: string; message: string }
  | { type: 'pong' }

// ── Processing stages ─────────────────────────────────────────────────────────

export const PROCESSING_STAGES = [
  { key: 'queued',           label: 'Queued',            pct: 5  },
  { key: 'fetching_metadata',label: 'Fetching video',    pct: 20 },
  { key: 'transcribing',     label: 'Transcribing',      pct: 45 },
  { key: 'generating_notes', label: 'Generating notes',  pct: 70 },
  { key: 'embedding',        label: 'Indexing for search',pct: 90 },
  { key: 'done',             label: 'Done!',              pct: 100},
] as const

export type ProcessingStage = typeof PROCESSING_STAGES[number]['key']

// ── Platform config ───────────────────────────────────────────────────────────

export const PLATFORM_CONFIG: Record<Platform, { label: string; color: string; bgColor: string }> = {
  youtube:   { label: 'YouTube',   color: '#ff0000', bgColor: '#fff0f0' },
  instagram: { label: 'Instagram', color: '#e1306c', bgColor: '#fff0f6' },
  tiktok:    { label: 'TikTok',    color: '#000000', bgColor: '#f0f0f0' },
  twitter:   { label: 'Twitter/X', color: '#1da1f2', bgColor: '#f0f8ff' },
  facebook:  { label: 'Facebook',  color: '#1877f2', bgColor: '#f0f4ff' },
  unknown:   { label: 'Video',     color: '#6b7280', bgColor: '#f9fafb' },
}
