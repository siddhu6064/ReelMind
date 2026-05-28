import { useUser } from '@clerk/clerk-react'
import { MessageSquare, Lock } from 'lucide-react'
import ChatPanel from '@/components/chat/ChatPanel'

export default function ChatPage() {
  const { user } = useUser()
  // Check Pro tier from public metadata (set by Stripe webhook)
  const isPro = (user?.publicMetadata?.tier as string) === 'pro'

  if (!isPro) {
    return (
      <div className="max-w-xl mx-auto px-6 py-20 text-center">
        <div className="w-14 h-14 rounded-2xl bg-brand-50 border border-brand-100 flex items-center justify-center mx-auto mb-5">
          <Lock size={22} className="text-brand-600" />
        </div>
        <h1 className="font-display font-extrabold text-2xl text-slate-900 mb-3">
          Library Chat is Pro
        </h1>
        <p className="text-slate-500 text-sm leading-relaxed mb-6">
          Ask questions across your entire note library. ReelMind uses AI to
          find the most relevant notes and synthesise an answer — with citations.
        </p>
        <div className="bg-white border border-slate-200 rounded-2xl p-5 mb-6 text-left space-y-2">
          {[
            '"Summarise everything I\'ve saved about investing"',
            '"What actions have I been meaning to take from my productivity notes?"',
            '"Find me all notes related to building an audience"',
          ].map((q) => (
            <p key={q} className="text-sm text-slate-600 bg-slate-50 px-3 py-2 rounded-xl italic">{q}</p>
          ))}
        </div>
        <a
          href="/settings#billing"
          className="inline-flex items-center gap-2 px-6 py-3 bg-brand-600 text-white text-sm font-semibold rounded-xl hover:bg-brand-700 transition-colors"
        >
          Upgrade to Pro — $9.99/mo
        </a>
      </div>
    )
  }

  return (
    <div className="max-w-3xl mx-auto px-6 py-8">
      <div className="flex items-center gap-2 mb-6">
        <MessageSquare size={22} className="text-brand-600" />
        <h1 className="font-display font-extrabold text-2xl text-slate-900">Library Chat</h1>
        <span className="text-xs font-bold px-2 py-0.5 bg-brand-100 text-brand-700 rounded-full ml-1">PRO</span>
      </div>
      <p className="text-sm text-slate-500 mb-6">
        Ask anything across your entire note library. I'll search your notes and synthesise an answer.
      </p>
      <ChatPanel
        mode="library"
        className="h-[600px]"
        suggestions={[
          'What have I saved about productivity?',
          'Summarise my finance and investing notes',
          'What cooking techniques have I learned?',
          'What are the most common action items across my notes?',
          'Find notes related to building habits',
        ]}
      />
    </div>
  )
}
