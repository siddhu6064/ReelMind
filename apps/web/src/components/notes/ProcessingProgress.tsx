import { cn } from '@/lib/utils'
import { PROCESSING_STAGES } from '@reelmind/shared'

interface Props {
  stage: string
  pct: number
  noteId: string
}

const STAGE_LABELS: Record<string, string> = {
  queued: 'Queued...',
  fetching_metadata: 'Fetching video info',
  transcribing: 'Transcribing audio',
  generating_notes: 'Generating notes with AI',
  embedding: 'Indexing for search',
  done: 'Complete!',
}

export default function ProcessingProgress({ stage, pct, noteId }: Props) {
  const label = STAGE_LABELS[stage] ?? 'Processing...'
  const isDone = stage === 'done'

  return (
    <div className="bg-white border border-slate-200 rounded-2xl p-4 animate-fade-in">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          {!isDone && (
            <span className="w-2 h-2 rounded-full bg-brand-600 animate-pulse-dot" />
          )}
          <span className="text-sm font-medium text-slate-700">{label}</span>
        </div>
        <span className="text-sm font-display font-bold text-brand-600">{pct}%</span>
      </div>

      {/* Progress bar */}
      <div className="h-1.5 bg-slate-100 rounded-full overflow-hidden">
        <div
          className="h-full bg-gradient-to-r from-brand-600 to-purple-500 rounded-full transition-all duration-700 ease-out"
          style={{ width: `${pct}%` }}
        />
      </div>

      {/* Stage dots */}
      <div className="flex items-center justify-between mt-3">
        {PROCESSING_STAGES.map((s) => {
          const reached = pct >= s.pct
          return (
            <div key={s.key} className="flex flex-col items-center gap-1">
              <div
                className={cn(
                  'w-1.5 h-1.5 rounded-full transition-colors duration-300',
                  reached ? 'bg-brand-600' : 'bg-slate-200'
                )}
              />
              <span className="text-[9px] text-slate-400 hidden sm:block">{s.label}</span>
            </div>
          )
        })}
      </div>
    </div>
  )
}
