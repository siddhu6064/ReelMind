import { useEffect } from 'react'
import { Routes, Route, Navigate } from 'react-router-dom'
import { useAuth, useUser, SignIn, SignUp } from '@clerk/clerk-react'
import { setTokenGetter } from '@/lib/api'
import { wsClient } from '@/lib/ws'
import { useNotesStore } from '@/stores/notes'
import AppLayout from '@/components/layout/AppLayout'
import ErrorBoundary from '@/components/ui/ErrorBoundary'
import ImportPage from '@/pages/ImportPage'
import LibraryPage from '@/pages/LibraryPage'
import NoteDetailPage from '@/pages/NoteDetailPage'
import CollectionsPage from '@/pages/CollectionsPage'
import CollectionDetailPage from '@/pages/CollectionDetailPage'
import ChatPage from '@/pages/ChatPage'
import SettingsPage from '@/pages/SettingsPage'
import LandingPage from '@/pages/LandingPage'

function AuthedApp() {
  const { getToken, userId } = useAuth()
  const { user } = useUser()
  const handleWSEvent = useNotesStore((s) => s.handleWSEvent)

  // Wire Clerk token into Axios
  useEffect(() => {
    setTokenGetter(() => getToken())
  }, [getToken])

  // Connect WebSocket
  useEffect(() => {
    if (!userId) return
    wsClient.connect(userId, () => getToken())
    const unsub = wsClient.on(handleWSEvent)
    return () => {
      unsub()
      wsClient.disconnect()
    }
  }, [userId, getToken, handleWSEvent])

  return (
    <AppLayout>
      <ErrorBoundary name="routes">
      <Routes>
        <Route path="/" element={<Navigate to="/import" replace />} />
        <Route path="/import" element={<ImportPage />} />
        <Route path="/library" element={<LibraryPage />} />
        <Route path="/notes/:id" element={<NoteDetailPage />} />
        <Route path="/collections" element={<CollectionsPage />} />
        <Route path="/collections/:id" element={<CollectionDetailPage />} />
        <Route path="/chat" element={<ChatPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/import" replace />} />
      </Routes>
      </ErrorBoundary>
    </AppLayout>
  )
}

export default function App() {
  const { isLoaded, isSignedIn } = useAuth()

  if (!isLoaded) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <div className="w-6 h-6 border-2 border-brand-600 border-t-transparent rounded-full animate-spin" />
      </div>
    )
  }

  if (!isSignedIn) {
    return (
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/sign-up" element={
          <div className="min-h-screen flex items-center justify-center bg-slate-50">
            <SignUp routing="path" path="/sign-up" afterSignUpUrl="/import" />
          </div>
        } />
        <Route path="*" element={
          <div className="min-h-screen flex items-center justify-center bg-slate-50">
            <SignIn routing="path" path="/sign-in" afterSignInUrl="/import" />
          </div>
        } />
      </Routes>
    )
  }

  return <AuthedApp />
}
