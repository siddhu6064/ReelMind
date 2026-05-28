import { useState, useCallback, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  ArrowLeft, Edit3, Check, X, Trash2, Download,
  Tag, Clock, ExternalLink, Sparkles, CheckSquare, Square,
} from 'lucide-react'
import { notesApi } from '@/lib/api'
import { useAutoSave } from '@/hooks/useAutoSave'
import { downloadNotePDF } from '@/lib/pdf'
import InsightsPanel from '@/components/notes/InsightsPanel'
import { track } from '@/lib/analytics'
import SaveIndicator from '@/components/ui/SaveIndicator'
import { cn, formatDate, getPlatformColor, getPlatformLabel, downloadBlob } from '@/lib/utils'
import VideoEmbed from '@/components/notes/VideoEmbed'
import ChatPanel from '@/components/chat/ChatPanel'
import type { Note } from '@reelmind/shared'

export default function NoteDetailPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const [editMode, setEditMode] = useState(false)
  const [editTitle, setEditTitle] = useState('')
  const [editTldr, setEditTldr] = useState('')
  const [editUserNotes, setEditUserNotes] = useState('')
  const [editTags, setEditTags] = useState('')

  // Auto-save user_notes field with 1s debounce
  const { saving: notesSaving, saved: notesSaved, error: notesError } = useAutoSave({
    value: editUserNotes,
    saveFn: async (val) => {
      if (!id || !editMode) return
      await notesApi.update(id, { user_notes: val })
      queryClient.invalidateQueries({ queryKey: ['note', id] })
      track.noteEdited('user_notes')
    },
    delay: 1000,
    enabled: editMode,
  })
  const [seekTo, setSeekTo] = useState<number | undefined>()
  const [activeTab, setActiveTab] = useState<'note' | 'chat'>('note')
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false)

  const { data: relatedNotes } = useQuery({
    queryKey: ['related', id],
    queryFn: async () => {
      if (!note?.tldr) return { results: [] }
      return notesApi.semanticSearch(note.tldr.slice(0, 150))
    },
    enabled: !!note?.tldr,
    staleTime: 120_000,
  })

  const { data: note, isLoading, error } = useQuery({
    queryKey: ['note', id],
    queryFn: () => notesApi.get(id!),
    enabled: !!id,
  })

  const updateMutation = useMutation({
    mutationFn: (data: Partial<Note>) => notesApi.update(id!, data as any),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['note', id] })
      queryClient.invalidateQueries({ queryKey: ['notes'] })
      setEditMode(false)
    },
  })

  const deleteMutation = useMutation({
    mutationFn: () => notesApi.delete(id!),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['notes'] })
      navigate('/library')
    },
  })

  const startEdit = useCallback(() => {
    if (!note) return
    setEditTitle(note.title)
    setEditTldr(note.tldr)
    setEditUserNotes(note.user_notes)
    setEditTags(note.tags.join(', '))
    setEditMode(true)
  }, [note])

  const saveEdit = () => {
    if (!note) return
    updateMutation.mutate({
      title: editTitle,
      tldr: editTldr,
      user_notes: editUserNotes,
      tags: editTags.split(',').map((t) => t.trim()).filter(Boolean),
    } as any)
  }

  const handlePushToNotion = async () => {
    if (!id) return
    track.exportTriggered('notion')
    try {
      await notesApi.pushToNotion(id)
      alert('Note pushed to Notion!')
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : 'Please connect Notion in Settings first.'
      alert(`Notion export failed: ${msg}`)
    }
  }

  const handleExportPDF = async () => {
    if (!note) return
    track.exportTriggered('pdf' as any)
    try {
      await downloadNotePDF(note)
    } catch (e) {
      console.error('PDF export failed:', e)
    }
  }

  const handleExportMarkdown = async () => {
    track.exportTriggered('markdown')
    if (!note) return
    const blob = await notesApi.exportMarkdown(id!)
    downloadBlob(blob, `${note.title.slice(0, 40)}.md`)
  }

  // Track note opened
  useEffect(() => { if (note) track.noteOpened(note.id, note.platform) }, [note?.id])

  if (isLoading) {
    return (
      <div className="p-8 max-w-4xl mx-auto">
        <div className="animate-pulse space-y-4">
          <div className="h-8 bg-slate-100 rounded-xl w-2/3" />
          <div className="aspect-video bg-slate-100 rounded-2xl" />
          <div className="space-y-2">
            {Array.from({ length: 5 }).map((_, i) => (
              <div key={i} className="h-4 bg-slate-100 rounded-lg" style={{ width: `${70 + i * 5}%` }} />
            ))}
          </div>
        </div>
      </div>
    )
  }

  if (error || !note) {
    return (
      <div className="p-8 text-center">
        <p className="text-slate-500">Note not found.</p>
        <button onClick={() => navigate('/library')} className="mt-3 text-brand-600 text-sm hover:underline">
          Back to library
        </button>
      </div>
    )
  }

  return (
    <div className="max-w-4xl mx-auto px-6 py-6">
      {/* Topbar */}
      <div className="flex items-center justify-between mb-6">
        <button
          onClick={() => navigate('/library')}
          className="flex items-center gap-1.5 text-sm text-slate-500 hover:text-slate-900 transition-colors"
        >
          <ArrowLeft size={15} /> Library
        </button>

        <div className="flex items-center gap-2">
          {editMode ? (
            <>
              <button onClick={() => setEditMode(false)}
                className="flex items-center gap-1.5 px-3 py-1.5 text-sm text-slate-600 border border-slate-200 rounded-xl hover:bg-slate-50">
                <X size={13} /> Cancel
              </button>
              <button onClick={saveEdit}
                disabled={updateMutation.isPending}
                className="flex items-center gap-1.5 px-3 py-1.5 text-sm bg-brand-600 text-white rounded-xl hover:bg-brand-700 disabled:opacity-50">
                <Check size={13} /> {updateMutation.isPending ? 'Saving…' : 'Save'}
              </button>
            </>
          ) : (
            <>
              <button onClick={handleExportMarkdown}
                className="flex items-center gap-1.5 px-3 py-1.5 text-sm text-slate-600 border border-slate-200 rounded-xl hover:bg-slate-50">
                <Download size={13} /> Export
              </button>
              <button onClick={startEdit}
                className="flex items-center gap-1.5 px-3 py-1.5 text-sm text-slate-600 border border-slate-200 rounded-xl hover:bg-slate-50">
                <Edit3 size={13} /> Edit
              </button>
              <button onClick={() => setShowDeleteConfirm(true)}
                className="flex items-center gap-1.5 px-3 py-1.5 text-sm text-red-500 border border-red-100 rounded-xl hover:bg-red-50">
                <Trash2 size={13} />
              </button>
            </>
          )}
        </div>
      </div>

      {/* Auto-save indicator */}
      {editMode && (
        <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '4px' }}>
          <SaveIndicator saving={notesSaving} saved={notesSaved} error={notesError} />
        </div>
      )}

      {/* Title */}
      {editMode ? (
        <input
          value={editTitle}
          onChange={(e) => setEditTitle(e.target.value)}
          className="w-full font-display font-extrabold text-[26px] text-slate-900 leading-tight tracking-tight bg-transparent border-b-2 border-brand-400 focus:outline-none mb-4"
        />
      ) : (
        <h1 className="font-display font-extrabold text-[26px] text-slate-900 leading-tight tracking-tight mb-2">
          {note.title}
        </h1>
      )}

      {/* Meta */}
      <div className="flex items-center gap-3 mb-6 flex-wrap">
        <span
          className="text-[12px] font-bold px-3 py-1 rounded-full text-white"
          style={{ background: getPlatformColor(note.platform) }}
        >
          {getPlatformLabel(note.platform)}
        </span>
        {note.duration_formatted && (
          <span className="text-xs text-slate-500 flex items-center gap-1">
            <Clock size={11} /> {note.duration_formatted}
          </span>
        )}
        <span className="text-xs text-slate-400">{formatDate(note.created_at)}</span>
        <a href={note.source_url} target="_blank" rel="noopener noreferrer"
          className="text-xs text-brand-600 flex items-center gap-1 hover:underline">
          <ExternalLink size={11} /> Original video
        </a>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 bg-slate-100 rounded-xl p-1 mb-6 w-fit">
        {(['note', 'chat'] as const).map((tab) => (
          <button key={tab} onClick={() => setActiveTab(tab)}
            className={cn(
              'px-4 py-1.5 rounded-lg text-sm font-medium capitalize transition-all',
              activeTab === tab ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-700'
            )}>
            {tab === 'chat' ? '✨ AI Chat' : '📄 Note'}
          </button>
        ))}
      </div>

      {activeTab === 'note' ? (
        <div className="space-y-6">
          {/* Video embed */}
          <VideoEmbed
            sourceUrl={note.source_url}
            platform={note.platform}
            thumbnailUrl={note.thumbnail_url}
            seekTo={seekTo}
            title={note.title}
          />

          {/* TL;DR */}
          <section className="bg-brand-50 border border-brand-100 rounded-2xl p-5">
            <h2 className="font-display font-bold text-sm text-brand-700 uppercase tracking-wider mb-2">TL;DR</h2>
            {editMode ? (
              <textarea
                value={editTldr}
                onChange={(e) => setEditTldr(e.target.value)}
                rows={3}
                className="w-full text-[15px] text-slate-800 leading-relaxed bg-white/60 border border-brand-200 rounded-xl p-3 focus:outline-none focus:ring-2 focus:ring-brand-400 resize-none"
              />
            ) : (
              <p className="text-[15px] text-slate-800 leading-relaxed">{note.tldr}</p>
            )}
          </section>

          {/* Key points */}
          {note.key_points.length > 0 && (
            <section className="bg-white border border-slate-200 rounded-2xl p-5">
              <h2 className="font-display font-bold text-sm text-slate-700 uppercase tracking-wider mb-4">
                Key Points
              </h2>
              <ul className="space-y-3">
                {note.key_points.map((kp, i) => (
                  <li key={i} className="flex items-start gap-3">
                    <button
                      onClick={() => setSeekTo(kp.timestamp_seconds)}
                      className="flex-shrink-0 font-mono text-[11px] bg-brand-50 text-brand-600 border border-brand-100 px-2 py-0.5 rounded-lg hover:bg-brand-100 transition-colors mt-0.5 font-medium"
                      title={`Jump to ${kp.timestamp} in video`}
                    >
                      {kp.timestamp}
                    </button>
                    <p className="text-[14px] text-slate-700 leading-relaxed">{kp.text}</p>
                  </li>
                ))}
              </ul>
              {seekTo != null && (
                <p className="mt-4 text-xs text-slate-400 flex items-center gap-1">
                  ↑ Click a timestamp to jump to that moment in the video above
                </p>
              )}
            </section>
          )}

          {/* Action items */}
          {note.action_items.length > 0 && (
            <section className="bg-white border border-slate-200 rounded-2xl p-5">
              <h2 className="font-display font-bold text-sm text-slate-700 uppercase tracking-wider mb-4">
                Action Items
              </h2>
              <ul className="space-y-2">
                {note.action_items.map((ai, i) => (
                  <li key={i} className="flex items-start gap-3">
                    {ai.completed
                      ? <CheckSquare size={16} className="text-green-500 flex-shrink-0 mt-0.5" />
                      : <Square size={16} className="text-slate-300 flex-shrink-0 mt-0.5" />}
                    <span className={cn(
                      'text-[14px] leading-relaxed',
                      ai.completed ? 'text-slate-400 line-through' : 'text-slate-700'
                    )}>
                      {ai.text}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )}

          {/* Quotes */}
          {note.quotes.length > 0 && (
            <section className="bg-white border border-slate-200 rounded-2xl p-5">
              <h2 className="font-display font-bold text-sm text-slate-700 uppercase tracking-wider mb-4">
                Notable Quotes
              </h2>
              <div className="space-y-4">
                {note.quotes.map((q, i) => (
                  <blockquote key={i} className="border-l-4 border-brand-300 pl-4">
                    <p className="text-[14px] text-slate-700 italic leading-relaxed">"{q.text}"</p>
                    <footer className="mt-1 flex items-center gap-2 text-xs text-slate-400">
                      {q.speaker && <span className="font-medium">— {q.speaker}</span>}
                      {q.timestamp && (
                        <button
                          onClick={() => setSeekTo(q.timestamp_seconds ?? 0)}
                          className="font-mono hover:text-brand-600 transition-colors"
                        >
                          [{q.timestamp}]
                        </button>
                      )}
                    </footer>
                  </blockquote>
                ))}
              </div>
            </section>
          )}

          {/* Tags */}
          <section>
            <div className="flex items-center gap-2 mb-2">
              <Tag size={13} className="text-slate-400" />
              <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Tags</span>
            </div>
            {editMode ? (
              <input
                value={editTags}
                onChange={(e) => setEditTags(e.target.value)}
                placeholder="tag1, tag2, tag3"
                className="w-full text-sm bg-white border border-slate-200 rounded-xl px-3 py-2 focus:outline-none focus:ring-2 focus:ring-brand-400"
              />
            ) : (
              <div className="flex flex-wrap gap-2">
                {note.tags.map((tag) => (
                  <span key={tag}
                    className="text-[12px] px-3 py-1 bg-brand-50 text-brand-600 border border-brand-100 rounded-full font-medium">
                    {tag}
                  </span>
                ))}
              </div>
            )}
          </section>

          {/* User notes */}
          <section className="bg-white border border-slate-200 rounded-2xl p-5">
            <h2 className="font-display font-bold text-sm text-slate-700 uppercase tracking-wider mb-3">
              My Notes
            </h2>
            {editMode ? (
              <textarea
                value={editUserNotes}
                onChange={(e) => setEditUserNotes(e.target.value)}
                rows={5}
                placeholder="Add your own thoughts, context, or annotations…"
                className="w-full text-[14px] text-slate-700 bg-slate-50 border border-slate-200 rounded-xl p-3 focus:outline-none focus:ring-2 focus:ring-brand-400 resize-none leading-relaxed"
              />
            ) : (
              note.user_notes ? (
                <p className="text-[14px] text-slate-700 leading-relaxed whitespace-pre-wrap">{note.user_notes}</p>
              ) : (
                <p className="text-[13px] text-slate-400 italic">
                  No personal notes yet. Click Edit to add your own thoughts.
                </p>
              )
            )}
          </section>
        </div>
      ) : (
        /* Chat tab */
        <ChatPanel
          mode="note"
          noteId={id}
          noteTitle={note.title}
          className="h-[600px]"
        />
      )}

      {/* Delete confirm dialog */}
      {showDeleteConfirm && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-2xl p-6 max-w-sm w-full shadow-xl">
            <h3 className="font-display font-bold text-lg text-slate-900 mb-2">Delete note?</h3>
            <p className="text-sm text-slate-500 mb-5">
              This will permanently delete "{note.title.slice(0, 40)}" and cannot be undone.
            </p>
            <div className="flex gap-3">
              <button onClick={() => setShowDeleteConfirm(false)}
                className="flex-1 px-4 py-2.5 text-sm border border-slate-200 rounded-xl hover:bg-slate-50 transition-colors">
                Cancel
              </button>
              <button
                onClick={() => deleteMutation.mutate()}
                disabled={deleteMutation.isPending}
                className="flex-1 px-4 py-2.5 text-sm bg-red-500 text-white rounded-xl hover:bg-red-600 transition-colors disabled:opacity-50">
                {deleteMutation.isPending ? 'Deleting…' : 'Delete'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
