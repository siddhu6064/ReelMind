import { useEffect, useCallback } from 'react'
import { useFonts } from 'expo-font'
import * as SplashScreen from 'expo-splash-screen'
import { Stack, useRouter } from 'expo-router'
import { ClerkProvider, ClerkLoaded, useAuth, useUser } from '@clerk/clerk-expo'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { GestureHandlerRootView } from 'react-native-gesture-handler'
import { useShareIntentContext, ShareIntentProvider } from 'expo-share-intent'
import * as SecureStore from 'expo-secure-store'
import { setMobileTokenGetter } from '@/lib/api'
import { identifyUser, resetAnalytics } from '@/lib/analytics'
import { registerBackgroundSync } from '@/lib/backgroundTask'
import { wsClient } from '@/lib/ws'
import {
  registerForPushNotifications,
  setupNotificationListeners,
} from '@/lib/notifications'
import { StatusBar } from 'expo-status-bar'
import * as Sentry from '@sentry/react-native'

const SENTRY_DSN = process.env.EXPO_PUBLIC_SENTRY_DSN ?? ''
if (SENTRY_DSN) {
  Sentry.init({
    dsn: SENTRY_DSN,
    environment: process.env.EXPO_PUBLIC_ENV ?? 'development',
    tracesSampleRate: 0.1,
    debug: false,
  })
}

SplashScreen.preventAutoHideAsync()

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 30_000, retry: 2 } },
})

// Clerk secure token cache for expo-secure-store
const tokenCache = {
  async getToken(key: string) {
    return SecureStore.getItemAsync(key)
  },
  async saveToken(key: string, value: string) {
    return SecureStore.setItemAsync(key, value)
  },
}

const CLERK_KEY = process.env.EXPO_PUBLIC_CLERK_PUBLISHABLE_KEY ?? ''

export default function RootLayout() {
  const [fontsLoaded] = useFonts({
    'DM-Sans': require('../assets/fonts/DMSans-Regular.ttf'),
    'DM-Sans-Medium': require('../assets/fonts/DMSans-Medium.ttf'),
    'Syne-Bold': require('../assets/fonts/Syne-Bold.ttf'),
    'Syne-ExtraBold': require('../assets/fonts/Syne-ExtraBold.ttf'),
  })

  const onLayoutRootView = useCallback(async () => {
    if (fontsLoaded) await SplashScreen.hideAsync()
  }, [fontsLoaded])

  if (!fontsLoaded) return null

  return (
    <GestureHandlerRootView style={{ flex: 1 }} onLayout={onLayoutRootView}>
      <ClerkProvider publishableKey={CLERK_KEY} tokenCache={tokenCache}>
        <ClerkLoaded>
          <QueryClientProvider client={queryClient}>
            <ShareIntentProvider>
              <AppCore />
            </ShareIntentProvider>
          </QueryClientProvider>
        </ClerkLoaded>
      </ClerkProvider>
      <StatusBar style="auto" />
    </GestureHandlerRootView>
  )
}

function AppCore() {
  const { isSignedIn, isLoaded, getToken, userId } = useAuth()
  const { user } = useUser()
  const router = useRouter()
  const { hasShareIntent } = useShareIntentContext()

  // Wire Clerk token into API client
  useEffect(() => {
    setMobileTokenGetter(() => getToken())
  }, [getToken])

  // Identify user in PostHog
  useEffect(() => {
    if (isSignedIn && userId) {
      identifyUser(userId, { email: user?.primaryEmailAddress?.emailAddress })
    } else if (!isSignedIn) {
      resetAnalytics()
    }
  }, [isSignedIn, userId])

  // Connect WebSocket when signed in
  useEffect(() => {
    if (!isSignedIn || !userId) return
    wsClient.connect(userId, () => getToken())
    return () => wsClient.disconnect()
  }, [isSignedIn, userId, getToken])

  // Register push notifications — after user has at least 1 note (right moment)
  useEffect(() => {
    if (!isSignedIn) return
    // Set up notification listeners immediately (needed to handle taps)
    const unsub = setupNotificationListeners((noteId) => {
      router.push(`/note/${noteId}`)
    })
    return unsub
  }, [isSignedIn, router])

  // Request push permission after first note is ready (non-intrusive timing)
  useEffect(() => {
    if (!isSignedIn) return
    const unsub = wsClient.on((event) => {
      if (event.type === 'note_ready') {
        // First note just completed — great time to ask for push permission
        registerForPushNotifications().catch(console.warn)
      }
    })
    return unsub
  }, [isSignedIn])

  // Handle incoming share intent — redirect to import tab with pre-filled URL
  useEffect(() => {
    if (hasShareIntent && isSignedIn) {
      router.replace('/(tabs)/')
    }
  }, [hasShareIntent, isSignedIn, router])

  return (
    <Stack screenOptions={{ headerShown: false }}>
      <Stack.Screen name="(tabs)" />
      <Stack.Screen
        name="note/[id]"
        options={{ presentation: 'card', headerShown: false }}
      />
      <Stack.Screen name="+not-found" />
    </Stack>
  )
}
