/**
 * Push notification service.
 * Registers device token with Expo and the ReelMind API.
 * Handles "your note is ready" deep-link on tap.
 */
import * as Device from 'expo-device'
import * as Notifications from 'expo-notifications'
import { Platform } from 'react-native'
import { usersApi } from './api'

// Configure how notifications appear when app is foregrounded
Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowAlert: true,
    shouldPlaySound: false,
    shouldSetBadge: true,
  }),
})

export async function registerForPushNotifications(): Promise<string | null> {
  if (!Device.isDevice) {
    console.warn('Push notifications require a physical device')
    return null
  }

  // Check / request permissions
  const { status: existing } = await Notifications.getPermissionsAsync()
  let finalStatus = existing

  if (existing !== 'granted') {
    const { status } = await Notifications.requestPermissionsAsync()
    finalStatus = status
  }

  if (finalStatus !== 'granted') {
    console.warn('Push notification permission denied')
    return null
  }

  // Android channel
  if (Platform.OS === 'android') {
    await Notifications.setNotificationChannelAsync('note-ready', {
      name: 'Note Ready',
      importance: Notifications.AndroidImportance.HIGH,
      vibrationPattern: [0, 250],
      lightColor: '#4538d1',
    })
  }

  // Get Expo push token
  try {
    const { data: token } = await Notifications.getExpoPushTokenAsync({
      projectId: process.env.EXPO_PUBLIC_EAS_PROJECT_ID,
    })

    // Register with ReelMind API
    await usersApi.registerPushToken(token)
    return token
  } catch (e) {
    console.warn('Failed to get push token:', e)
    return null
  }
}

export function setupNotificationListeners(
  onNoteReady: (noteId: string) => void
): () => void {
  // Tap on notification when app is backgrounded
  const tapSub = Notifications.addNotificationResponseReceivedListener((response) => {
    const data = response.notification.request.content.data as Record<string, unknown>
    const noteId = data?.note_id as string | undefined
    if (noteId) onNoteReady(noteId)
  })

  // Notification received while app is foregrounded
  const receiveSub = Notifications.addNotificationReceivedListener((notification) => {
    console.log('Notification received in foreground:', notification.request.content.title)
  })

  return () => {
    tapSub.remove()
    receiveSub.remove()
  }
}

export async function setBadgeCount(count: number): Promise<void> {
  try {
    await Notifications.setBadgeCountAsync(count)
  } catch {}
}
