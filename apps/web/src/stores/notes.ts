import { create } from 'zustand'
import type { NoteListItem, WSEvent } from '@reelmind/shared'

interface ProcessingJob {
  noteId: string
  jobId: string
  stage: string
  pct: number
}

interface NotesStore {
  // Live processing jobs (cleared on note_ready or error)
  processingJobs: Record<string, ProcessingJob>

  // Library cache (populated by react-query, not directly here)
  // Just track invalidation signals
  lastImportedNoteId: string | null

  // Actions
  handleWSEvent: (event: WSEvent) => void
  addProcessingJob: (noteId: string, jobId: string) => void
  clearJob: (noteId: string) => void
}

const STAGE_PCT: Record<string, number> = {
  queued: 5,
  fetching_metadata: 20,
  transcribing: 45,
  generating_notes: 70,
  embedding: 90,
  done: 100,
}

export const useNotesStore = create<NotesStore>((set) => ({
  processingJobs: {},
  lastImportedNoteId: null,

  addProcessingJob: (noteId, jobId) =>
    set((s) => ({
      processingJobs: {
        ...s.processingJobs,
        [noteId]: { noteId, jobId, stage: 'queued', pct: 5 },
      },
    })),

  handleWSEvent: (event) => {
    if (event.type === 'progress') {
      set((s) => ({
        processingJobs: {
          ...s.processingJobs,
          [event.note_id]: {
            noteId: event.note_id,
            jobId: event.job_id,
            stage: event.stage,
            pct: STAGE_PCT[event.stage] ?? 50,
          },
        },
      }))
    } else if (event.type === 'note_ready') {
      set((s) => {
        const jobs = { ...s.processingJobs }
        delete jobs[event.note_id]
        return { processingJobs: jobs, lastImportedNoteId: event.note_id }
      })
    } else if (event.type === 'error') {
      set((s) => {
        const jobs = { ...s.processingJobs }
        delete jobs[event.note_id]
        return { processingJobs: jobs }
      })
    }
  },

  clearJob: (noteId) =>
    set((s) => {
      const jobs = { ...s.processingJobs }
      delete jobs[noteId]
      return { processingJobs: jobs }
    }),
}))
