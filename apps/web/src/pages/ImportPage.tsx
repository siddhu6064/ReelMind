import { useState, useRef, FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { ArrowRight, Link2, Sparkles, Clock } from 'lucide-react'
import { notesApi, usersApi } from '@/lib/api'
import UpgradePrompt from '@/components/billing/UpgradePrompt'
import { useNotesStore } from '@/stores/notes'
import { track } from '@/lib/analytics'
import { cn, detectPlatform, getPlatformColor, getPlatformLabel } from '@/lib/utils'
import ProcessingProgress from '@/components/notes/ProcessingProgress'

const SUPPORTED_PLATFORMS = ['YouTube', 'Instagram', 'TikTok', 'Twitter/X', 'Facebook']

const EXAMPLE_URLS = [
  'https://www.youtube.com/watch?v=...',
  'https://www.tiktok.com/@user/video/...',
  'https://www.instagram.com/reel/...',
]

export default function ImportPage() {
  const [url, setUrl] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [showUpgrade, setShowUpgrade] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { data: me } = useQuery({ queryKey: ['me'], queryFn: usersApi.me })
  const notesUsed = me?.notes_this_month ?? 0
  const notesLimit = 10
  const { processingJobs, addProcessingJob } = useNotesStore()
  const activeJobs = Object.values(processingJobs)

  const detectedPlatform = url ? detectPlatform(url) : null
  const isValidUrl = url.startsWith('http') && detectedPlatform && detectedPlatform !== 'unknown'

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!url.trim() || isLoading) return
    setError(null)
    setIsLoading(true)
    track.noteImportStarted(detectedPlatform ?? 'unknown')

    try {
      const result = await notesApi.import(url.trim())
      addProcessingJob(result.note_id, result.job_id)
      setUrl('')
      queryClient.invalidateQueries({ queryKey: ['notes'] })
      queryClient.invalidateQueries({ queryKey: ['me'] })
      if ((notesUsed + 1) >= 8) setShowUpgrade(true)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to import. Please try again.')
    } finally {
      setIsLoading(false)
    }
  }

  const handlePaste = async () => {
    try {
      const text = await navigator.clipboard.readText()
      if (text.startsWith('http')) setUrl(text)
    } catch {}
  }

  return (
    <div className="max-w-2xl mx-auto px-6 py-12">

      {/* Hero */}
      <div className="text-center mb-10">
        <div className="inline-flex items-center gap-2 bg-brand-50 text-brand-600 border border-brand-100 rounded-full px-4 py-1.5 text-sm font-medium mb-5">
          <span className="w-2 h-2 rounded-full bg-brand-600 animate-pulse-dot" />
          Instant AI notes
        </div>
        <h1 className="font-display font-extrabold text-[36px] text-slate-900 leading-[1.05] tracking-tight mb-3">
          Paste a video.<br />
          <span className="text-brand-600">Get structured notes.</span>
        </h1>
        <p className="text-slate-500 text-[15px] leading-relaxed">
          Share any YouTube, Instagram, TikTok, Twitter, or Facebook video
          and get a TL;DR, key points with timestamps, and action items in under 60 seconds.
        </p>
      </div>

      {/* Import form */}
      <form onSubmit={handleSubmit} className="mb-6">
        <div className={cn(
          'flex items-center gap-2 bg-white border-2 rounded-2xl px-4 py-3 transition-all',
          isValidUrl ? 'border-brand-500' : 'border-slate-200 focus-within:border-brand-400',
        )}>
          {/* Platform indicator */}
          <div className="flex-shrink-0 w-7 h-7 rounded-lg flex items-center justify-center"
            style={isValidUrl ? { background: `${getPlatformColor(detectedPlatform!)}22` } : { background: '#f1f5f9' }}>
            <Link2 size={14}
              style={isValidUrl ? { color: getPlatformColor(detectedPlatform!) } : { color: '#94a3b8' }} />
          </div>

          <input
            ref={inputRef}
            type="url"
            value={url}
            onChange={(e) => { setUrl(e.target.value); setError(null) }}
            placeholder="Paste a video URL…"
            className="flex-1 bg-transparent text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none"
            autoFocus
          />

          {/* Platform badge */}
          {isValidUrl && (
            <span
              className="text-[11px] font-bold px-2.5 py-1 rounded-full text-white flex-shrink-0"
              style={{ background: getPlatformColor(detectedPlatform!) }}
            >
              {getPlatformLabel(detectedPlatform!)}
            </span>
          )}

          {/* Clear button */}
          {url && !isLoading && (
            <button type="button" onClick={() => setUrl('')}
              className="text-slate-400 hover:text-slate-600 text-lg leading-none flex-shrink-0">
              ×
            </button>
          )}

          {/* Submit */}
          <button
            type="submit"
            disabled={!isValidUrl || isLoading}
            className={cn(
              'flex-shrink-0 flex items-center gap-1.5 px-4 py-2 rounded-xl text-sm font-semibold transition-all',
              isValidUrl && !isLoading
                ? 'bg-brand-600 text-white hover:bg-brand-700'
                : 'bg-slate-100 text-slate-400 cursor-not-allowed'
            )}
          >
            {isLoading ? (
              <div className="w-4 h-4 border-2 border-white/40 border-t-white rounded-full animate-spin" />
            ) : (
              <ArrowRight size={15} />
            )}
            {isLoading ? 'Queuing…' : 'Import'}
          </button>
        </div>

        {/* Paste shortcut */}
        {!url && (
          <button type="button" onClick={handlePaste}
            className="mt-2 text-xs text-slate-400 hover:text-brand-600 flex items-center gap-1 transition-colors">
            <span>⌘V</span> Paste from clipboard
          </button>
        )}

        {/* Error */}
        {error && (
          <p className="mt-2 text-sm text-red-500 flex items-center gap-1.5">
            <span>⚠</span> {error}
          </p>
        )}
      </form>

      {/* Supported platforms */}
      <div className="flex items-center gap-2 justify-center mb-10 flex-wrap">
        <span className="text-xs text-slate-400">Works with:</span>
        {SUPPORTED_PLATFORMS.map((p) => (
          <span key={p} className="text-xs text-slate-500 bg-slate-100 px-2.5 py-1 rounded-full">{p}</span>
        ))}
      </div>

      {/* Active processing queue */}
      {activeJobs.length > 0 && (
        <div className="mb-8">
          <h2 className="font-display font-bold text-sm text-slate-700 mb-3 flex items-center gap-2">
            <Clock size={14} className="text-brand-600" />
            Processing ({activeJobs.length})
          </h2>
          <div className="space-y-3">
            {activeJobs.map((job) => (
              <ProcessingProgress
                key={job.noteId}
                stage={job.stage}
                pct={job.pct}
                noteId={job.noteId}
              />
            ))}
          </div>
        </div>
      )}

      {/* Feature cards */}
      <div className="grid grid-cols-3 gap-3">
        {[
          { icon: '⚡', title: 'Under 60s', desc: 'From URL to structured note in under a minute' },
          { icon: '🎯', title: 'Timestamps', desc: 'Every key point links back to the exact video moment' },
          { icon: '🤖', title: 'AI chat', desc: 'Ask questions about any note or your entire library' },
        ].map((f) => (
          <div key={f.title} className="bg-white border border-slate-100 rounded-2xl p-4 text-center">
            <div className="text-2xl mb-2">{f.icon}</div>
            <h3 className="font-display font-bold text-[13px] text-slate-900 mb-1">{f.title}</h3>
            <p className="text-[11px] text-slate-500 leading-relaxed">{f.desc}</p>
          </div>
        ))}
      </div>
    </div>
      {showUpgrade && (
        <UpgradePrompt
          used={notesUsed + 1}
          limit={notesLimit}
          onClose={() => setShowUpgrade(false)}
        />
      )}
    </>
  )
}
