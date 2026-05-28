import { useEffect, useRef, useState } from 'react'
import { Search, X, Loader2 } from 'lucide-react'
import { cn } from '@/lib/utils'

interface Props {
  onSearch: (query: string, mode: 'semantic' | 'keyword') => void
  isLoading?: boolean
  placeholder?: string
  className?: string
}

export default function SearchBar({ onSearch, isLoading, placeholder = 'Search notes…', className }: Props) {
  const [query, setQuery] = useState('')
  const [mode, setMode] = useState<'semantic' | 'keyword'>('semantic')
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const MIN_CHARS = mode === 'semantic' ? 3 : 1
  const DEBOUNCE = 300

  // Debounced search trigger
  useEffect(() => {
    if (timerRef.current) clearTimeout(timerRef.current)
    if (query.length >= MIN_CHARS) {
      timerRef.current = setTimeout(() => onSearch(query, mode), DEBOUNCE)
    } else if (query.length === 0) {
      onSearch('', mode)
    }
    return () => { if (timerRef.current) clearTimeout(timerRef.current) }
  }, [query, mode])

  return (
    <div className={cn('flex items-center gap-2', className)}>
      {/* Search input */}
      <div className="relative flex-1">
        <span className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400">
          {isLoading
            ? <Loader2 size={16} className="animate-spin" />
            : <Search size={16} />}
        </span>
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={placeholder}
          className="w-full pl-9 pr-9 py-2.5 text-sm bg-white border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent placeholder:text-slate-400"
        />
        {query && (
          <button
            onClick={() => { setQuery(''); onSearch('', mode) }}
            className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
          >
            <X size={14} />
          </button>
        )}
      </div>

      {/* Mode toggle */}
      <div className="flex items-center bg-slate-100 rounded-xl p-1 text-xs font-medium gap-0.5">
        {(['semantic', 'keyword'] as const).map((m) => (
          <button
            key={m}
            onClick={() => setMode(m)}
            className={cn(
              'px-3 py-1.5 rounded-lg transition-all capitalize',
              mode === m
                ? 'bg-white text-slate-900 shadow-sm'
                : 'text-slate-500 hover:text-slate-700'
            )}
          >
            {m === 'semantic' ? 'AI' : 'Keyword'}
          </button>
        ))}
      </div>
    </div>
  )
}
