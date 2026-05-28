import { Check, Loader2, AlertCircle } from 'lucide-react'
import { cn } from '@/lib/utils'

interface Props {
  saving: boolean
  saved: boolean
  error: boolean
  className?: string
}

export default function SaveIndicator({ saving, saved, error, className }: Props) {
  if (!saving && !saved && !error) return null

  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-full transition-all',
        saving && 'bg-slate-100 text-slate-500',
        saved && 'bg-green-50 text-green-700',
        error && 'bg-red-50 text-red-600',
        className
      )}
    >
      {saving && <><Loader2 size={11} className="animate-spin" /> Saving…</>}
      {saved && <><Check size={11} /> Saved</>}
      {error && <><AlertCircle size={11} /> Save failed</>}
    </span>
  )
}
