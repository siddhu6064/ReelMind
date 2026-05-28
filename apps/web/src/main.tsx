import React from 'react'
import ReactDOM from 'react-dom/client'
import { ClerkProvider, useUser } from '@clerk/clerk-react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import './index.css'
import { initAnalytics, identifyUser, resetAnalytics } from '@/lib/analytics'

const CLERK_KEY = import.meta.env.VITE_CLERK_PUBLISHABLE_KEY
if (!CLERK_KEY) throw new Error('VITE_CLERK_PUBLISHABLE_KEY is required')

initAnalytics()

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 2,
      refetchOnWindowFocus: false,
    },
  },
})

// Inner component so we can access Clerk's useUser hook
function AnalyticsIdentifier() {
  const { user, isSignedIn } = useUser()
  React.useEffect(() => {
    if (isSignedIn && user) {
      identifyUser(user.id, {
        email: user.primaryEmailAddress?.emailAddress,
        platform: 'web',
      })
    } else if (isSignedIn === false) {
      resetAnalytics()
    }
  }, [isSignedIn, user?.id])
  return null
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <ClerkProvider publishableKey={CLERK_KEY}>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <AnalyticsIdentifier />
          <App />
        </BrowserRouter>
      </QueryClientProvider>
    </ClerkProvider>
  </React.StrictMode>
)
