import { useRef, useState, useEffect, useCallback } from 'react'
import { Send, Loader2, Sparkles } from 'lucide-react'
import { cn } from '@/lib/utils'
import { chatApi } from '@/lib/api'

interface Message {
  role: 'user' | 'assistant'
  content: string
}

interface Props {
  mode: 'note' | 'library'
  noteId?: string           // required when mode === 'note'
  noteTitle?: string
  className?: string
  suggestions?: string[]
}

const DEFAULT_NOTE_CHIPS = [
  'Summarise the key takeaways',
  'What are the most important action items?',
  'Explain the main concept in simpler terms',
  'What should I do this week based on this?',
]

const DEFAULT_LIBRARY_CHIPS = [
  'What have I saved about productivity?',
  'Summarise my finance notes',
  'What actions have I been meaning to take?',
  'Find me notes related to learning',
]

export default function ChatPanel({ mode, noteId, noteTitle, className, suggestions }: Props) {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [isStreaming, setIsStreaming] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const bottomRef = useRef<HTMLDivElement>(null)
  const abortRef = useRef<AbortController | null>(null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  const chips = suggestions ?? (mode === 'note' ? DEFAULT_NOTE_CHIPS : DEFAULT_LIBRARY_CHIPS)

  // Auto-scroll on new content
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const sendMessage = useCallback(async (text: string) => {
    if (!text.trim() || isStreaming) return
    setError(null)

    const userMsg: Message = { role: 'user', content: text.trim() }
    setMessages((prev) => [...prev, userMsg])
    setInput('')

    // Resize textarea
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
    }

    // Placeholder for streaming response
    setMessages((prev) => [...prev, { role: 'assistant', content: '' }])
    setIsStreaming(true)

    abortRef.current = new AbortController()

    try {
      const history = [...messages, userMsg].map((m) => ({ role: m.role, content: m.content }))

      const onToken = (token: string) => {
        setMessages((prev) => {
          const updated = [...prev]
          const last = updated[updated.length - 1]
          if (last?.role === 'assistant') {
            updated[updated.length - 1] = { ...last, content: last.content + token }
          }
          return updated
        })
      }

      if (mode === 'note' && noteId) {
        await chatApi.streamNoteChat(noteId, text.trim(), history, onToken, abortRef.current.signal)
      } else {
        await chatApi.streamLibraryChat(text.trim(), history, onToken, abortRef.current.signal)
      }
    } catch (e: unknown) {
      if (e instanceof Error && e.name === 'AbortError') return
      setError('Something went wrong. Please try again.')
      setMessages((prev) => prev.slice(0, -1)) // remove empty assistant bubble
    } finally {
      setIsStreaming(false)
    }
  }, [mode, noteId, messages, isStreaming])

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage(input)
    }
  }

  const handleTextareaChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInput(e.target.value)
    e.target.style.height = 'auto'
    e.target.style.height = `${Math.min(e.target.scrollHeight, 160)}px`
  }

  return (
    <div className={cn('flex flex-col bg-white border border-slate-200 rounded-2xl overflow-hidden', className)}>
      {/* Header */}
      <div className="flex items-center gap-2 px-4 py-3 border-b border-slate-100">
        <Sparkles size={15} className="text-brand-600" />
        <span className="text-sm font-semibold text-slate-800">
          {mode === 'note' ? `Ask about${noteTitle ? ` "${noteTitle.slice(0, 30)}…"` : ' this note'}` : 'Chat with your library'}
        </span>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4 min-h-0 max-h-[420px] scrollbar-thin">
        {messages.length === 0 && (
          <div className="text-center py-6">
            <Sparkles size={24} className="mx-auto text-brand-200 mb-2" />
            <p className="text-sm text-slate-400">
              {mode === 'note'
                ? 'Ask anything about this video'
                : 'Ask anything across your note library'}
            </p>
          </div>
        )}

        {messages.map((msg, i) => (
          <div key={i} className={cn('flex', msg.role === 'user' ? 'justify-end' : 'justify-start')}>
            <div
              className={cn(
                'max-w-[85%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed',
                msg.role === 'user'
                  ? 'bg-brand-600 text-white rounded-br-md'
                  : 'bg-slate-50 text-slate-800 border border-slate-100 rounded-bl-md'
              )}
            >
              {msg.content || (
                isStreaming && i === messages.length - 1 ? (
                  <span className="flex gap-1">
                    <span className="w-1.5 h-1.5 bg-slate-400 rounded-full animate-bounce [animation-delay:0ms]" />
                    <span className="w-1.5 h-1.5 bg-slate-400 rounded-full animate-bounce [animation-delay:150ms]" />
                    <span className="w-1.5 h-1.5 bg-slate-400 rounded-full animate-bounce [animation-delay:300ms]" />
                  </span>
                ) : null
              )}
            </div>
          </div>
        ))}

        {error && (
          <p className="text-xs text-red-500 text-center">{error}</p>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Suggestion chips */}
      {messages.length === 0 && (
        <div className="px-4 pb-3 flex flex-wrap gap-2">
          {chips.map((chip) => (
            <button
              key={chip}
              onClick={() => sendMessage(chip)}
              className="text-xs px-3 py-1.5 bg-brand-50 text-brand-600 border border-brand-100 rounded-full hover:bg-brand-100 transition-colors"
            >
              {chip}
            </button>
          ))}
        </div>
      )}

      {/* Input */}
      <div className="border-t border-slate-100 px-3 py-3 flex items-end gap-2">
        <textarea
          ref={textareaRef}
          value={input}
          onChange={handleTextareaChange}
          onKeyDown={handleKeyDown}
          placeholder="Ask a question…"
          rows={1}
          disabled={isStreaming}
          className="flex-1 resize-none text-sm bg-slate-50 border border-slate-200 rounded-xl px-3 py-2.5 focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent placeholder:text-slate-400 disabled:opacity-50 max-h-40 scrollbar-thin"
        />
        <button
          onClick={() => sendMessage(input)}
          disabled={!input.trim() || isStreaming}
          className="flex-shrink-0 w-9 h-9 rounded-xl bg-brand-600 text-white flex items-center justify-center disabled:opacity-40 hover:bg-brand-700 transition-colors"
        >
          {isStreaming
            ? <Loader2 size={15} className="animate-spin" />
            : <Send size={15} />}
        </button>
      </div>
    </div>
  )
}
