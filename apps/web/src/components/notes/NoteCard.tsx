import { useNavigate } from 'react-router-dom'
import { Calendar, Clock } from 'lucide-react'
import type { NoteListItem } from '@reelmind/shared'
import { cn, formatDate, getPlatformColor, getPlatformLabel } from '@/lib/utils'

interface Props {
  note: NoteListItem
  className?: string
}

export default function NoteCard({ note, className }: Props) {
  const navigate = useNavigate()
  const platformColor = getPlatformColor(note.platform)
  const platformLabel = getPlatformLabel(note.platform)

  return (
    <article
      onClick={() => navigate(`/notes/${note.id}`)}
      className={cn(
        'group bg-white border border-slate-200 rounded-2xl overflow-hidden cursor-pointer',
        'hover:shadow-md hover:border-slate-300 transition-all duration-200',
        className
      )}
    >
      {/* Thumbnail */}
      <div className="relative aspect-video bg-slate-100 overflow-hidden">
        {note.thumbnail_url ? (
          <img
            src={note.thumbnail_url}
            alt={note.title}
            className="w-full h-full object-cover group-hover:scale-[1.02] transition-transform duration-300"
            loading="lazy"
            onError={(e) => {
              (e.target as HTMLImageElement).style.display = 'none'
            }}
          />
        ) : (
          <div className="w-full h-full flex items-center justify-center">
            <div
              className="w-10 h-10 rounded-full flex items-center justify-center text-white font-bold text-lg"
              style={{ background: platformColor }}
            >
              {platformLabel[0]}
            </div>
          </div>
        )}

        {/* Platform badge */}
        <span
          className="absolute top-2 left-2 text-[10px] font-bold px-2 py-0.5 rounded-full text-white"
          style={{ background: platformColor }}
        >
          {platformLabel}
        </span>

        {/* Duration */}
        {note.duration_formatted && (
          <span className="absolute bottom-2 right-2 text-[11px] font-medium bg-black/70 text-white px-1.5 py-0.5 rounded">
            {note.duration_formatted}
          </span>
        )}
      </div>

      {/* Content */}
      <div className="p-4">
        <h3 className="font-display font-bold text-[14px] text-slate-900 line-clamp-2 leading-snug mb-2">
          {note.title || 'Processing…'}
        </h3>

        {note.tldr && (
          <p className="text-[13px] text-slate-500 line-clamp-2 leading-relaxed mb-3">
            {note.tldr}
          </p>
        )}

        {/* Tags */}
        {note.tags.length > 0 && (
          <div className="flex flex-wrap gap-1 mb-3">
            {note.tags.slice(0, 3).map((tag) => (
              <span
                key={tag}
                className="text-[11px] px-2 py-0.5 bg-brand-50 text-brand-600 rounded-full font-medium"
              >
                {tag}
              </span>
            ))}
            {note.tags.length > 3 && (
              <span className="text-[11px] px-2 py-0.5 bg-slate-100 text-slate-500 rounded-full">
                +{note.tags.length - 3}
              </span>
            )}
          </div>
        )}

        {/* Footer */}
        <div className="flex items-center gap-3 text-[11px] text-slate-400">
          <span className="flex items-center gap-1">
            <Calendar size={11} />
            {formatDate(note.created_at)}
          </span>
        </div>
      </div>
    </article>
  )
}
