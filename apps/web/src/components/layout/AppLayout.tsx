import type { ReactNode } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { UserButton, useUser } from '@clerk/clerk-react'
import {
  Download,
  Library,
  MessageSquare,
  Plus,
  Settings,
  FolderOpen,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { useNotesStore } from '@/stores/notes'
import { usersApi } from '@/lib/api'
import { useQuery } from '@tanstack/react-query'

const NAV = [
  { to: '/import',      icon: Plus,          label: 'Import'      },
  { to: '/library',     icon: Library,        label: 'Library'     },
  { to: '/collections', icon: FolderOpen,     label: 'Collections' },
  { to: '/chat',        icon: MessageSquare,  label: 'Chat'        },
  { to: '/settings',    icon: Settings,       label: 'Settings'    },
]

interface Props { children: ReactNode }

export default function AppLayout({ children }: Props) {
  const { user } = useUser()
  const processingJobs = useNotesStore((s) => s.processingJobs)
  const activeJobs = Object.keys(processingJobs).length
  const { data: me } = useQuery({ queryKey: ['me'], queryFn: usersApi.me, staleTime: 60_000 })
  const notesUsed = me?.notes_this_month ?? 0
  const isPro = me?.tier === 'pro'

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50">
      {/* Sidebar */}
      <aside className="w-[220px] flex-shrink-0 bg-white border-r border-slate-100 flex flex-col">
        {/* Logo */}
        <div className="px-5 py-5 border-b border-slate-100">
          <span className="font-display font-extrabold text-[20px] text-slate-900 tracking-tight">
            Reel<span className="text-brand-600">Mind</span>
          </span>
        </div>

        {/* Navigation */}
        <nav className="flex-1 py-4 px-3 space-y-0.5">
          {NAV.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors',
                  isActive
                    ? 'bg-brand-50 text-brand-600'
                    : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                )
              }
            >
              <Icon size={17} />
              <span>{label}</span>
              {label === 'Import' && activeJobs > 0 && (
                <span className="ml-auto bg-brand-600 text-white text-[10px] font-bold px-1.5 py-0.5 rounded-full">
                  {activeJobs}
                </span>
              )}
            </NavLink>
          ))}
        </nav>

        {/* User */}
        <div className="p-4 border-t border-slate-100">
          <div className="flex items-center gap-3">
            <UserButton afterSignOutUrl="/" />
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-slate-900 truncate">
                {user?.firstName} {user?.lastName}
              </p>
              <p className="text-xs text-slate-400 truncate">
                {user?.primaryEmailAddress?.emailAddress}
              </p>
            </div>
          </div>
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 overflow-y-auto">
        {children}
      </main>
    </div>
  )
}
