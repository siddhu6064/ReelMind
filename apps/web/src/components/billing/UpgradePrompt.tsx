import { X, Zap } from 'lucide-react'

interface Props {
  used: number
  limit: number
  onClose: () => void
}

export default function UpgradePrompt({ used, limit, onClose }: Props) {
  const pct = Math.round((used / limit) * 100)
  const isAtLimit = used >= limit

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4 animate-fade-in">
      <div className="bg-white rounded-2xl max-w-sm w-full shadow-2xl overflow-hidden">
        {/* Header gradient */}
        <div className="bg-gradient-to-br from-brand-600 to-purple-600 p-6 text-white relative">
          <button
            onClick={onClose}
            className="absolute top-4 right-4 p-1 rounded-lg hover:bg-white/20 transition-colors"
          >
            <X size={16} />
          </button>
          <div className="w-10 h-10 rounded-xl bg-white/20 flex items-center justify-center mb-3">
            <Zap size={20} fill="white" />
          </div>
          <h2 className="font-display font-extrabold text-xl leading-tight">
            {isAtLimit ? "You've hit your limit" : 'Running low on notes'}
          </h2>
          <p className="text-white/80 text-sm mt-1">
            {used} of {limit} free notes used this month
          </p>
        </div>

        {/* Usage bar */}
        <div className="px-6 pt-5">
          <div className="h-2 bg-slate-100 rounded-full overflow-hidden mb-1">
            <div
              className="h-full rounded-full bg-gradient-to-r from-brand-600 to-purple-500"
              style={{ width: `${pct}%` }}
            />
          </div>
          <p className="text-[11px] text-slate-400 text-right">{pct}% used</p>
        </div>

        {/* Features list */}
        <div className="px-6 py-4">
          <p className="text-sm font-semibold text-slate-800 mb-3">
            Upgrade to Pro to unlock:
          </p>
          <ul className="space-y-2">
            {[
              { icon: '∞', text: 'Unlimited notes & collections' },
              { icon: '🤖', text: 'Library-wide AI chat (across all notes)' },
              { icon: 'N', text: 'Push notes to Notion automatically' },
              { icon: '⚡', text: 'Priority processing queue' },
            ].map((f) => (
              <li key={f.text} className="flex items-center gap-3 text-sm text-slate-600">
                <span className="w-6 h-6 rounded-lg bg-brand-50 text-brand-600 flex items-center justify-center text-[11px] font-bold flex-shrink-0">
                  {f.icon}
                </span>
                {f.text}
              </li>
            ))}
          </ul>
        </div>

        {/* CTA */}
        <div className="px-6 pb-6 space-y-2">
          <a
            href="/api/v1/billing/checkout"
            className="flex items-center justify-center gap-2 w-full py-3 bg-brand-600 text-white text-sm font-bold rounded-xl hover:bg-brand-700 transition-colors"
          >
            <Zap size={15} fill="white" />
            Upgrade to Pro — $9.99/mo
          </a>
          <button
            onClick={onClose}
            className="w-full py-2.5 text-sm text-slate-500 hover:text-slate-700 transition-colors"
          >
            {isAtLimit ? 'Continue with free plan' : 'Maybe later'}
          </button>
        </div>
      </div>
    </div>
  )
}
