import { useState } from 'react'
import { ExternalLink, Play } from 'lucide-react'
import type { Platform } from '@reelmind/shared'
import { cn, getYouTubeVideoId, getPlatformLabel, getPlatformColor } from '@/lib/utils'

interface Props {
  sourceUrl: string
  platform: Platform
  thumbnailUrl?: string | null
  seekTo?: number   // seconds — jump to this timestamp on click
  title?: string
  className?: string
}

export default function VideoEmbed({ sourceUrl, platform, thumbnailUrl, seekTo, title, className }: Props) {
  const [active, setActive] = useState(false)

  const embedUrl = buildEmbedUrl(platform, sourceUrl, seekTo)

  // Platforms we can embed inline
  const canEmbed = platform === 'youtube' && embedUrl

  const handleActivate = () => {
    if (canEmbed) setActive(true)
    else window.open(buildPlatformUrl(platform, sourceUrl, seekTo), '_blank')
  }

  return (
    <div className={cn('relative rounded-2xl overflow-hidden bg-slate-900', className)}>
      {canEmbed && active ? (
        <iframe
          src={embedUrl}
          className="w-full aspect-video"
          allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
          allowFullScreen
          title={title ?? 'Video'}
        />
      ) : (
        <button
          onClick={handleActivate}
          className="group relative w-full aspect-video flex items-center justify-center"
        >
          {/* Thumbnail */}
          {thumbnailUrl ? (
            <img
              src={thumbnailUrl}
              alt={title ?? 'Video thumbnail'}
              className="absolute inset-0 w-full h-full object-cover"
            />
          ) : (
            <div
              className="absolute inset-0 w-full h-full"
              style={{ background: `linear-gradient(135deg, ${getPlatformColor(platform)}22, ${getPlatformColor(platform)}44)` }}
            />
          )}

          {/* Overlay */}
          <div className="absolute inset-0 bg-black/30 group-hover:bg-black/20 transition-colors" />

          {/* Play button */}
          <div className="relative z-10 flex flex-col items-center gap-3">
            <div className="w-16 h-16 rounded-full bg-white/90 group-hover:bg-white flex items-center justify-center shadow-xl transition-all group-hover:scale-105">
              <Play size={24} className="ml-1" style={{ color: getPlatformColor(platform) }} fill="currentColor" />
            </div>
            {seekTo != null && seekTo > 0 && (
              <span className="bg-black/70 text-white text-xs font-medium px-3 py-1 rounded-full">
                Jump to {formatSeconds(seekTo)}
              </span>
            )}
          </div>

          {/* Platform badge + external link */}
          <div className="absolute top-3 right-3 flex items-center gap-2">
            <span
              className="text-[11px] font-bold px-2.5 py-1 rounded-full text-white shadow"
              style={{ background: getPlatformColor(platform) }}
            >
              {getPlatformLabel(platform)}
            </span>
            <a
              href={sourceUrl}
              target="_blank"
              rel="noopener noreferrer"
              onClick={(e) => e.stopPropagation()}
              className="p-1.5 bg-black/60 hover:bg-black/80 rounded-full text-white transition-colors"
            >
              <ExternalLink size={12} />
            </a>
          </div>
        </button>
      )}
    </div>
  )
}

function buildEmbedUrl(platform: Platform, url: string, seekTo?: number): string | null {
  if (platform === 'youtube') {
    const vid = getYouTubeVideoId(url)
    if (!vid) return null
    const params = new URLSearchParams({ rel: '0', modestbranding: '1' })
    if (seekTo) params.set('start', String(Math.floor(seekTo)))
    return `https://www.youtube.com/embed/${vid}?${params}`
  }
  return null
}

function buildPlatformUrl(platform: Platform, url: string, seekTo?: number): string {
  if (platform === 'youtube' && seekTo) {
    const vid = getYouTubeVideoId(url)
    if (vid) return `https://youtu.be/${vid}?t=${Math.floor(seekTo)}`
  }
  return url
}

function formatSeconds(s: number): string {
  const m = Math.floor(s / 60)
  const sec = s % 60
  return `${m}:${sec.toString().padStart(2, '0')}`
}
