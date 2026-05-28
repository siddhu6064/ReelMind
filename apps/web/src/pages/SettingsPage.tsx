import { useUser, useClerk } from '@clerk/clerk-react'
import { useQuery } from '@tanstack/react-query'
import { User, Zap, CreditCard, LogOut, ExternalLink } from 'lucide-react'
import { usersApi } from '@/lib/api'
import { cn } from '@/lib/utils'

const FREE_NOTE_LIMIT = 10

export default function SettingsPage() {
  const { user } = useUser()
  const { signOut } = useClerk()

  const { data: me } = useQuery({
    queryKey: ['me'],
    queryFn: usersApi.me,
  })

  const isPro = me?.tier === 'pro'
  const notesUsed = me?.notes_this_month ?? 0
  const usagePct = Math.min(100, (notesUsed / FREE_NOTE_LIMIT) * 100)

  return (
    <div className="max-w-2xl mx-auto px-6 py-8">
      <h1 className="font-display font-extrabold text-2xl text-slate-900 mb-6">Settings</h1>

      {/* Account */}
      <section className="bg-white border border-slate-200 rounded-2xl overflow-hidden mb-4">
        <div className="flex items-center gap-3 px-5 py-4 border-b border-slate-100">
          <User size={16} className="text-slate-400" />
          <h2 className="font-display font-bold text-sm text-slate-800 uppercase tracking-wider">Account</h2>
        </div>
        <div className="p-5 flex items-center gap-4">
          {user?.imageUrl && (
            <img src={user.imageUrl} alt="Avatar"
              className="w-12 h-12 rounded-full border border-slate-200" />
          )}
          <div className="flex-1">
            <p className="font-medium text-slate-900">
              {user?.firstName} {user?.lastName}
            </p>
            <p className="text-sm text-slate-400 mt-0.5">
              {user?.primaryEmailAddress?.emailAddress}
            </p>
          </div>
          <a
            href={`https://accounts.clerk.dev/user`}
            target="_blank"
            rel="noopener noreferrer"
            className="text-xs text-brand-600 hover:underline flex items-center gap-1"
          >
            Manage <ExternalLink size={10} />
          </a>
        </div>
      </section>

      {/* Usage */}
      <section className="bg-white border border-slate-200 rounded-2xl overflow-hidden mb-4">
        <div className="flex items-center gap-3 px-5 py-4 border-b border-slate-100">
          <Zap size={16} className="text-slate-400" />
          <h2 className="font-display font-bold text-sm text-slate-800 uppercase tracking-wider">Usage</h2>
        </div>
        <div className="p-5">
          {isPro ? (
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-xl bg-brand-100 flex items-center justify-center">
                <Zap size={16} className="text-brand-600" fill="currentColor" />
              </div>
              <div>
                <p className="font-medium text-slate-900">Pro plan — unlimited notes</p>
                {me?.subscription_ends_at && (
                  <p className="text-xs text-slate-400 mt-0.5">
                    Renews {new Date(me.subscription_ends_at).toLocaleDateString()}
                  </p>
                )}
              </div>
            </div>
          ) : (
            <>
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm text-slate-700">Notes this month</span>
                <span className={cn(
                  'text-sm font-bold font-display',
                  notesUsed >= FREE_NOTE_LIMIT ? 'text-red-500' : 'text-slate-900'
                )}>
                  {notesUsed} / {FREE_NOTE_LIMIT}
                </span>
              </div>
              <div className="h-2 bg-slate-100 rounded-full overflow-hidden mb-3">
                <div
                  className={cn(
                    'h-full rounded-full transition-all',
                    usagePct >= 100 ? 'bg-red-500' : usagePct >= 80 ? 'bg-amber-500' : 'bg-brand-600'
                  )}
                  style={{ width: `${usagePct}%` }}
                />
              </div>
              <p className="text-xs text-slate-400">
                Resets on the 1st of each month.{' '}
                {notesUsed >= 8 && <span className="text-amber-600 font-medium">Running low — </span>}
                <a href="#billing" className="text-brand-600 hover:underline">Upgrade to Pro</a> for unlimited.
              </p>
            </>
          )}
        </div>
      </section>

      {/* Billing */}
      <section className="bg-white border border-slate-200 rounded-2xl overflow-hidden mb-4" id="billing">
        <div className="flex items-center gap-3 px-5 py-4 border-b border-slate-100">
          <CreditCard size={16} className="text-slate-400" />
          <h2 className="font-display font-bold text-sm text-slate-800 uppercase tracking-wider">Billing</h2>
        </div>
        <div className="p-5">
          {isPro ? (
            <div className="flex items-center justify-between">
              <div>
                <p className="font-medium text-slate-900">Pro plan · $9.99/mo</p>
                <p className="text-xs text-slate-400 mt-0.5">Unlimited notes, library chat, Notion export</p>
              </div>
              <a
                href="/api/v1/billing/portal"
                className="text-sm text-brand-600 border border-brand-200 px-4 py-2 rounded-xl hover:bg-brand-50 transition-colors"
              >
                Manage subscription
              </a>
            </div>
          ) : (
            <div className="flex items-start gap-4">
              <div className="flex-1">
                <p className="font-medium text-slate-900 mb-1">Upgrade to Pro</p>
                <ul className="text-xs text-slate-500 space-y-1 mb-4">
                  {[
                    'Unlimited notes & collections',
                    'Library-wide AI chat',
                    'Notion export integration',
                    'Priority processing queue',
                  ].map((f) => (
                    <li key={f} className="flex items-center gap-1.5">
                      <span className="text-brand-600">✓</span> {f}
                    </li>
                  ))}
                </ul>
                <a
                  href="/api/v1/billing/checkout"
                  className="inline-flex items-center gap-2 px-5 py-2.5 bg-brand-600 text-white text-sm font-semibold rounded-xl hover:bg-brand-700 transition-colors"
                >
                  Upgrade — $9.99/mo
                </a>
              </div>
            </div>
          )}
        </div>
      </section>

      {/* Notion */}
      <section className="bg-white border border-slate-200 rounded-2xl overflow-hidden mb-4">
        <div className="flex items-center gap-3 px-5 py-4 border-b border-slate-100">
          <span className="text-slate-400 font-bold text-sm">N</span>
          <h2 className="font-display font-bold text-sm text-slate-800 uppercase tracking-wider">Notion</h2>
          {!isPro && (
            <span className="ml-auto text-[10px] font-bold px-2 py-0.5 bg-brand-100 text-brand-700 rounded-full">
              PRO
            </span>
          )}
        </div>
        <div className="p-5">
          {!isPro ? (
            <p className="text-sm text-slate-500">
              Connect Notion to export notes directly to your workspace.{' '}
              <a href="#billing" className="text-brand-600 hover:underline">Upgrade to Pro</a> to unlock.
            </p>
          ) : (
            <div className="flex items-center justify-between">
              <p className="text-sm text-slate-700">Push notes directly to Notion pages</p>
              <a
                href="/api/v1/notion/auth"
                className="text-sm text-brand-600 border border-brand-200 px-4 py-2 rounded-xl hover:bg-brand-50 transition-colors"
              >
                Connect Notion
              </a>
            </div>
          )}
        </div>
      </section>

      {/* Sign out */}
      <button
        onClick={() => signOut()}
        className="flex items-center gap-2 text-sm text-slate-500 hover:text-red-500 transition-colors mt-2"
      >
        <LogOut size={14} /> Sign out
      </button>
    </div>
  )
}
