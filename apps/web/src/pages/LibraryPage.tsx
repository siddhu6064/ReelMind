import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { BookOpen, Filter, RefreshCw } from 'lucide-react'
import { notesApi } from '@/lib/api'
import { useNotesStore } from '@/stores/notes'
import type { NoteListItem, Platform, SearchResult } from '@reelmind/shared'
import NoteCard from '@/components/notes/NoteCard'
import SearchBar from '@/components/search/SearchBar'
import ProcessingProgress from '@/components/notes/ProcessingProgress'
import { cn } from '@/lib/utils'

const PLATFORMS: { value: Platform | ''; label: string }[] = [
  { value: '', label: 'All platforms' },
  { value: 'youtube', label: 'YouTube' },
  { value: 'instagram', label: 'Instagram' },
  { value: 'tiktok', label: 'TikTok' },
  { value: 'twitter', label: 'Twitter/X' },
  { value: 'facebook', label: 'Facebook' },
]

const SORTS = [
  { value: 'newest', label: 'Newest first' },
  { value: 'oldest', label: 'Oldest first' },
  { value: 'title', label: 'Title A→Z' },
] as const

export default function LibraryPage() {
  const [platform, setPlatform] = useState<Platform | ''>('')
  const [sort, setSort] = useState<'newest' | 'oldest' | 'title'>('newest')
  const [page, setPage] = useState(1)
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState<SearchResult[] | null>(null)
  const [isSearching, setIsSearching] = useState(false)

  const processingJobs = useNotesStore((s) => s.processingJobs)
  const lastImportedNoteId = useNotesStore((s) => s.lastImportedNoteId)
  const activeJobs = Object.values(processingJobs)

  const { data, isLoading, refetch, isRefetching } = useQuery({
    queryKey: ['notes', { platform, sort, page }],
    queryFn: () => notesApi.list({ platform: platform || undefined, sort, page }),
  })

  const handleSearch = async (q: string, mode: 'semantic' | 'keyword') => {
    setSearchQuery(q)
    if (!q) { setSearchResults(null); return }

    setIsSearching(true)
    try {
      const res = mode === 'semantic'
        ? await notesApi.semanticSearch(q)
        : await notesApi.keywordSearch(q)
      setSearchResults(res.results)
    } catch {
      setSearchResults([])
    } finally {
      setIsSearching(false)
    }
  }

  const totalNotes = data?.total ?? 0
  const totalPages = Math.ceil(totalNotes / 20)
  const notes = data?.notes ?? []

  // Convert search results to NoteListItem shape for NoteCard
  const searchNotes: NoteListItem[] = (searchResults ?? []).map((r) => ({
    id: r.note_id,
    title: r.title,
    tldr: r.tldr,
    platform: r.platform,
    thumbnail_url: r.thumbnail_url,
    tags: r.tags ?? [],
    status: 'complete' as const,
    duration_formatted: null,
    source_url: '',
    created_at: '',
  }))

  const displayNotes = searchQuery ? searchNotes : notes

  return (
    <div className="flex h-full">
      {/* Filter sidebar */}
      <aside className="w-56 flex-shrink-0 border-r border-slate-100 bg-white p-5 space-y-6">
        <div>
          <h3 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-3 flex items-center gap-2">
            <Filter size={11} /> Platform
          </h3>
          <div className="space-y-1">
            {PLATFORMS.map((p) => (
              <button
                key={p.value}
                onClick={() => { setPlatform(p.value as Platform | ''); setPage(1) }}
                className={cn(
                  'w-full text-left px-3 py-2 rounded-xl text-sm transition-colors',
                  platform === p.value
                    ? 'bg-brand-50 text-brand-600 font-medium'
                    : 'text-slate-600 hover:bg-slate-50'
                )}
              >
                {p.label}
              </button>
            ))}
          </div>
        </div>

        <div>
          <h3 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-3">Sort</h3>
          <div className="space-y-1">
            {SORTS.map((s) => (
              <button
                key={s.value}
                onClick={() => setSort(s.value)}
                className={cn(
                  'w-full text-left px-3 py-2 rounded-xl text-sm transition-colors',
                  sort === s.value
                    ? 'bg-brand-50 text-brand-600 font-medium'
                    : 'text-slate-600 hover:bg-slate-50'
                )}
              >
                {s.label}
              </button>
            ))}
          </div>
        </div>

        {totalNotes > 0 && (
          <p className="text-xs text-slate-400 pt-2 border-t border-slate-100">
            {totalNotes} {totalNotes === 1 ? 'note' : 'notes'} saved
          </p>
        )}
      </aside>

      {/* Main */}
      <div className="flex-1 overflow-y-auto">
        <div className="p-6">
          {/* Header */}
          <div className="flex items-center justify-between mb-5">
            <h1 className="font-display font-extrabold text-2xl text-slate-900 flex items-center gap-2">
              <BookOpen size={22} className="text-brand-600" />
              Library
            </h1>
          </div>

          {/* Search */}
          <SearchBar
            onSearch={handleSearch}
            isLoading={isSearching}
            placeholder="Search your notes semantically or by keyword…"
            className="mb-6"
          />

          {/* Active jobs */}
          {activeJobs.length > 0 && !searchQuery && (
            <div className="mb-6 space-y-3">
              {activeJobs.map((job) => (
                <ProcessingProgress
                  key={job.noteId}
                  stage={job.stage}
                  pct={job.pct}
                  noteId={job.noteId}
                />
              ))}
            </div>
          )}

          {/* Search info */}
          {searchQuery && (
            <p className="text-sm text-slate-500 mb-4">
              {isSearching
                ? 'Searching…'
                : `${searchNotes.length} result${searchNotes.length !== 1 ? 's' : ''} for "${searchQuery}"`}
            </p>
          )}

          {/* Grid */}
          {isLoading && !searchQuery ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {Array.from({ length: 6 }).map((_, i) => (
                <div key={i} className="bg-white border border-slate-100 rounded-2xl overflow-hidden animate-pulse">
                  <div className="aspect-video bg-slate-100" />
                  <div className="p-4 space-y-2">
                    <div className="h-4 bg-slate-100 rounded-lg w-3/4" />
                    <div className="h-3 bg-slate-100 rounded-lg w-full" />
                    <div className="h-3 bg-slate-100 rounded-lg w-2/3" />
                  </div>
                </div>
              ))}
            </div>
          ) : displayNotes.length > 0 ? (
            <>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {displayNotes.map((note) => (
                  <NoteCard key={note.id} note={note} />
                ))}
              </div>

              {/* Pagination */}
              {!searchQuery && totalPages > 1 && (
                <div className="flex items-center justify-center gap-2 mt-8">
                  <button
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    disabled={page === 1}
                    className="px-4 py-2 text-sm border border-slate-200 rounded-xl disabled:opacity-40 hover:bg-slate-50 transition-colors"
                  >
                    ← Prev
                  </button>
                  <span className="text-sm text-slate-500">
                    Page {page} of {totalPages}
                  </span>
                  <button
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                    disabled={page === totalPages}
                    className="px-4 py-2 text-sm border border-slate-200 rounded-xl disabled:opacity-40 hover:bg-slate-50 transition-colors"
                  >
                    Next →
                  </button>
                </div>
              )}
            </>
          ) : (
            /* Empty state */
            <div className="text-center py-20">
              <div className="text-5xl mb-4">
                {searchQuery ? '🔍' : '📚'}
              </div>
              <h3 className="font-display font-bold text-lg text-slate-800 mb-2">
                {searchQuery ? 'No results found' : 'Your library is empty'}
              </h3>
              <p className="text-slate-400 text-sm">
                {searchQuery
                  ? `Try a different search term or switch between AI and keyword search`
                  : 'Import your first video to get started'}
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
