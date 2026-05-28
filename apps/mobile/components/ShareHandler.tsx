/**
 * ShareHandler — the most important component in the mobile app.
 *
 * When a user shares a video URL from YouTube, Instagram, TikTok, etc.
 * to ReelMind via the iOS Share Extension or Android intent, this component:
 *   1. Receives the URL from expo-share-intent
 *   2. Validates it's a supported platform
 *   3. Submits it to the ReelMind API
 *   4. Shows real-time processing progress
 *   5. Navigates to the note on completion
 *
 * This is the CORE mobile value proposition — the entire reason
 * the app exists on iOS and Android.
 */
import { useEffect, useRef, useState } from 'react'
import {
  View,
  Text,
  StyleSheet,
  ActivityIndicator,
  Pressable,
  Linking,
} from 'react-native'
import { useRouter } from 'expo-router'
import { useShareIntentContext } from 'expo-share-intent'
import { LinearGradient } from 'expo-linear-gradient'
import * as Haptics from 'expo-haptics'
import { Ionicons } from '@expo/vector-icons'
import { notesApi } from '@/lib/api'
import { wsClient } from '@/lib/ws'
import type { WSEvent } from '@reelmind/shared'

type Stage =
  | 'idle'
  | 'detecting'
  | 'queuing'
  | 'queued'
  | 'fetching_metadata'
  | 'transcribing'
  | 'generating_notes'
  | 'embedding'
  | 'done'
  | 'error'

const STAGE_LABELS: Record<string, string> = {
  idle: '',
  detecting: 'Detecting platform…',
  queuing: 'Sending to ReelMind…',
  queued: 'Queued',
  fetching_metadata: 'Fetching video info…',
  transcribing: 'Transcribing audio…',
  generating_notes: 'Generating notes with AI…',
  embedding: 'Indexing for search…',
  done: 'Note ready!',
  error: 'Processing failed',
}

const STAGE_PCT: Record<string, number> = {
  queued: 5,
  fetching_metadata: 20,
  transcribing: 45,
  generating_notes: 70,
  embedding: 90,
  done: 100,
}

const SUPPORTED_PATTERNS = [
  /youtube\.com|youtu\.be/i,
  /instagram\.com/i,
  /tiktok\.com/i,
  /twitter\.com|x\.com/i,
  /facebook\.com|fb\.watch/i,
]

function isSupportedUrl(url: string): boolean {
  return SUPPORTED_PATTERNS.some((p) => p.test(url))
}

interface Props {
  onDismiss?: () => void
}

export default function ShareHandler({ onDismiss }: Props) {
  const { shareIntent, resetShareIntent, hasShareIntent } = useShareIntentContext()
  const router = useRouter()
  const [stage, setStage] = useState<Stage>('idle')
  const [pct, setPct] = useState(0)
  const [noteId, setNoteId] = useState<string | null>(null)
  const [errorMsg, setErrorMsg] = useState('')
  const sharedUrl = useRef<string | null>(null)

  // Subscribe to WebSocket events
  useEffect(() => {
    const unsub = wsClient.on((event: WSEvent) => {
      if (!sharedUrl.current) return

      if (event.type === 'progress') {
        setStage(event.stage as Stage)
        setPct(STAGE_PCT[event.stage] ?? 50)
      } else if (event.type === 'note_ready') {
        setStage('done')
        setPct(100)
        setNoteId(event.note_id)
        Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success)
      } else if (event.type === 'error') {
        setStage('error')
        setErrorMsg(event.message)
        Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error)
      }
    })
    return unsub
  }, [])

  // Handle incoming share intent
  useEffect(() => {
    if (!hasShareIntent || !shareIntent) return

    const url = shareIntent.webUrl ?? shareIntent.text ?? ''
    if (!url) return

    sharedUrl.current = url
    handleSharedUrl(url)
  }, [hasShareIntent, shareIntent])

  const handleSharedUrl = async (url: string) => {
    setStage('detecting')

    if (!isSupportedUrl(url)) {
      setStage('error')
      setErrorMsg('This URL is not supported. Try YouTube, Instagram, TikTok, Twitter, or Facebook.')
      return
    }

    setStage('queuing')

    try {
      const result = await notesApi.import(url)
      setNoteId(result.note_id)
      setStage('queued')
      setPct(5)
      Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light)
    } catch (e: unknown) {
      setStage('error')
      setErrorMsg(e instanceof Error ? e.message : 'Failed to queue video')
    }
  }

  const handleOpenNote = () => {
    if (!noteId) return
    resetShareIntent()
    router.push(`/note/${noteId}`)
    onDismiss?.()
  }

  const handleDismiss = () => {
    resetShareIntent()
    sharedUrl.current = null
    setStage('idle')
    setPct(0)
    setNoteId(null)
    onDismiss?.()
  }

  if (!hasShareIntent || stage === 'idle') return null

  const isProcessing = !['done', 'error'].includes(stage)
  const label = STAGE_LABELS[stage] ?? 'Processing…'

  return (
    <View style={styles.overlay}>
      <LinearGradient
        colors={['#4538d1', '#7c3aed']}
        style={styles.card}
        start={{ x: 0, y: 0 }}
        end={{ x: 1, y: 1 }}
      >
        {/* Header */}
        <View style={styles.header}>
          <Text style={styles.appName}>ReelMind</Text>
          <Pressable onPress={handleDismiss} hitSlop={12}>
            <Ionicons name="close" size={20} color="rgba(255,255,255,0.7)" />
          </Pressable>
        </View>

        {/* URL preview */}
        {sharedUrl.current && (
          <Text style={styles.urlPreview} numberOfLines={1} ellipsizeMode="middle">
            {sharedUrl.current}
          </Text>
        )}

        {/* Status */}
        {stage === 'done' ? (
          <View style={styles.doneContainer}>
            <View style={styles.checkCircle}>
              <Ionicons name="checkmark" size={32} color="#4538d1" />
            </View>
            <Text style={styles.doneTitle}>Note ready!</Text>
            <Text style={styles.doneSubtitle}>
              Your note has been generated. You can keep using your phone.
            </Text>
            <Pressable style={styles.openButton} onPress={handleOpenNote}>
              <Text style={styles.openButtonText}>Open Note →</Text>
            </Pressable>
          </View>
        ) : stage === 'error' ? (
          <View style={styles.errorContainer}>
            <Ionicons name="warning" size={32} color="#fbbf24" />
            <Text style={styles.errorTitle}>Processing failed</Text>
            <Text style={styles.errorMsg}>{errorMsg}</Text>
            <Pressable style={styles.dismissButton} onPress={handleDismiss}>
              <Text style={styles.dismissText}>Dismiss</Text>
            </Pressable>
          </View>
        ) : (
          <View style={styles.progressContainer}>
            {/* Stage label */}
            <View style={styles.stageLabelRow}>
              <ActivityIndicator color="rgba(255,255,255,0.9)" size="small" />
              <Text style={styles.stageLabel}>{label}</Text>
            </View>

            {/* Progress bar */}
            <View style={styles.progressTrack}>
              <View style={[styles.progressFill, { width: `${pct}%` }]} />
            </View>

            <Text style={styles.pctText}>{pct}%</Text>

            <Text style={styles.backgroundNote}>
              You can close this — we'll notify you when it's done.
            </Text>
          </View>
        )}
      </LinearGradient>
    </View>
  )
}

const styles = StyleSheet.create({
  overlay: {
    position: 'absolute',
    bottom: 100,
    left: 16,
    right: 16,
    zIndex: 999,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.3,
    shadowRadius: 20,
    elevation: 20,
  },
  card: {
    borderRadius: 24,
    padding: 20,
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 12,
  },
  appName: {
    fontFamily: 'Syne-ExtraBold',
    fontSize: 18,
    color: '#fff',
    letterSpacing: -0.5,
  },
  urlPreview: {
    fontSize: 12,
    color: 'rgba(255,255,255,0.6)',
    marginBottom: 16,
    fontFamily: 'DM-Sans',
  },
  progressContainer: { gap: 10 },
  stageLabelRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  stageLabel: {
    color: '#fff',
    fontFamily: 'DM-Sans-Medium',
    fontSize: 15,
    flex: 1,
  },
  progressTrack: {
    height: 6,
    backgroundColor: 'rgba(255,255,255,0.2)',
    borderRadius: 3,
    overflow: 'hidden',
  },
  progressFill: {
    height: '100%',
    backgroundColor: '#a8f7d4',
    borderRadius: 3,
  },
  pctText: {
    color: 'rgba(255,255,255,0.7)',
    fontSize: 12,
    fontFamily: 'DM-Sans',
    textAlign: 'right',
  },
  backgroundNote: {
    color: 'rgba(255,255,255,0.55)',
    fontSize: 12,
    fontFamily: 'DM-Sans',
    marginTop: 4,
  },
  doneContainer: { alignItems: 'center', gap: 10 },
  checkCircle: {
    width: 56,
    height: 56,
    borderRadius: 28,
    backgroundColor: '#a8f7d4',
    alignItems: 'center',
    justifyContent: 'center',
  },
  doneTitle: {
    color: '#fff',
    fontFamily: 'Syne-Bold',
    fontSize: 20,
  },
  doneSubtitle: {
    color: 'rgba(255,255,255,0.7)',
    fontSize: 13,
    fontFamily: 'DM-Sans',
    textAlign: 'center',
    lineHeight: 18,
  },
  openButton: {
    backgroundColor: '#a8f7d4',
    paddingHorizontal: 24,
    paddingVertical: 12,
    borderRadius: 16,
    marginTop: 4,
  },
  openButtonText: {
    color: '#1a4731',
    fontFamily: 'Syne-Bold',
    fontSize: 15,
  },
  errorContainer: { alignItems: 'center', gap: 8 },
  errorTitle: { color: '#fff', fontFamily: 'Syne-Bold', fontSize: 17 },
  errorMsg: {
    color: 'rgba(255,255,255,0.7)',
    fontSize: 13,
    fontFamily: 'DM-Sans',
    textAlign: 'center',
  },
  dismissButton: {
    paddingHorizontal: 20,
    paddingVertical: 10,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.3)',
    marginTop: 4,
  },
  dismissText: { color: '#fff', fontFamily: 'DM-Sans-Medium', fontSize: 14 },
})
