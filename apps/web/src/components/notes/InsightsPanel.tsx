/**
 * InsightsPanel — "What you can do with this note"
 * Shows:
 *   1. AI-generated action suggestions from the insights service
 *   2. Related notes carousel (via vector similarity)
 * Rendered on NoteDetailPage below the AI chat panel.
 */
import { Lightbulb, ArrowRight, Sparkles, RefreshCw } from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { notesApi } from '@/lib/api'
import { cn, getPlatformColor, getPlatformLabel } from '@/lib/utils'
import type { Note } from '@reelmind/shared'

interface Props {
  note: Note
  className?: string
}

export default function InsightsPanel({ note, className }: Props) {
  const navigate = useNavigate()

  // Related notes via semantic search on note's TL;DR
  const { data: relatedData, isLoading: relatedLoading, refetch } = useQuery({
    queryKey: ['related', note.id],
    queryFn: () => notesApi.semanticSearch(note.tldr.slice(0, 200)),
    enabled: !!note.tldr,
    staleTime: 5 * 60_000,
    select: (d) => d.results.filter((r) => r.id !== note.id).slice(0, 4),
  })

  // Action suggestions derived from action_items (if no backend insights yet, show action items as suggestions)
  const suggestions = note.action_items.slice(0, 3).map((ai) => ai.text)

  return (
    <div className={cn('space-y-4', className)}>
      {/* Header */}
      <div className="flex items-center gap-2">
        <Lightbulb size={16} className="text-amber-500" />
        <h3 className="font-display font-bold text-sm text-slate-900 uppercase tracking-wider">
          AI Insights
        </h3>
      </div>

      {/* Action suggestions */}
      {suggestions.length > 0 && (
        <div className="bg-amber-50 border border-amber-100 rounded-2xl p-4">
          <p className="text-xs font-semibold text-amber-700 uppercase tracking-wider mb-3 flex items-center gap-1.5">
            <Sparkles size={12} />
            What you can do with this note
          </p>
          <ul className="space-y-2">
            {suggestions.map((s, i) => (
              <li key={i} className="flex items-start gap-2.5 text-sm text-amber-900">
                <ArrowRight size={13} className="mt-0.5 text-amber-500 flex-shrink-0" />
                {s}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Related notes carousel */}
      <div>
        <div className="flex items-center justify-between mb-2">
          <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
            Related notes
          </p>
          <button
            onClick={() => refetch()}
            className="text-slate-400 hover:text-brand-600 transition-colors"
            title="Refresh related notes"
          >
            <RefreshCw size={13} />
          </button>
        </div>

        {relatedLoading && (
          <div className="flex gap-3 overflow-x-auto pb-1">
            {Array.from({ length: 3 }).map((_, i) => (
              <div key={i} className="flex-shrink-0 w-52 h-28 bg-slate-100 rounded-xl animate-pulse" />
            ))}
          </div>
        )}

        {!relatedLoading && (!relatedData || relatedData.length === 0) && (
          <p className="text-sm text-slate-400 italic">
            No similar notes found yet — save more videos to discover connections.
          </p>
        )}

        {!relatedLoading && relatedData && relatedData.length > 0 && (
          <div className="flex gap-3 overflow-x-auto pb-2 -mx-1 px-1">
            {relatedData.map((related) => (
              <button
                key={related.id}
                onClick={() => navigate(`/notes/${related.id}`)}
                className="flex-shrink-0 w-52 text-left bg-white border border-slate-100 rounded-xl p-3 hover:border-brand-200 hover:shadow-sm transition-all group"
              >
                {/* Platform badge */}
                <div
                  className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold text-white mb-2"
                  style={{ backgroundColor: getPlatformColor(related.platform) }}
                >
                  {getPlatformLabel(related.platform)}
                </div>

                {/* Title */}
                <p className="text-[13px] font-semibold text-slate-800 leading-tight mb-1 group-hover:text-brand-700 transition-colors line-clamp-2">
                  {related.title}
                </p>

                {/* TL;DR snippet */}
                {related.tldr && (
                  <p className="text-[11px] text-slate-400 leading-snug line-clamp-2">
                    {related.tldr}
                  </p>
                )}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
