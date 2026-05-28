import { useState, useEffect } from 'react'
import {
  View,
  Text,
  TextInput,
  Pressable,
  ScrollView,
  StyleSheet,
  KeyboardAvoidingView,
  Platform,
  Alert,
} from 'react-native'
import { SafeAreaView } from 'react-native-safe-area-context'
import { useRouter } from 'expo-router'
import { useQueryClient } from '@tanstack/react-query'
import * as Haptics from 'expo-haptics'
import * as Clipboard from 'expo-clipboard'
import { Ionicons } from '@expo/vector-icons'
import { notesApi } from '@/lib/api'
import { wsClient } from '@/lib/ws'
import ShareHandler from '@/components/ShareHandler'
import type { WSEvent } from '@reelmind/shared'

const SUPPORTED = ['YouTube', 'TikTok', 'Instagram', 'Twitter/X', 'Facebook']

interface ProcessingJob {
  noteId: string
  stage: string
  pct: number
}

const STAGE_PCT: Record<string, number> = {
  queued: 5, fetching_metadata: 20, transcribing: 45,
  generating_notes: 70, embedding: 90, done: 100,
}

export default function ImportTab() {
  const [url, setUrl] = useState('')
  const [loading, setLoading] = useState(false)
  const [jobs, setJobs] = useState<Record<string, ProcessingJob>>({})
  const router = useRouter()
  const queryClient = useQueryClient()

  // Listen for WebSocket progress events
  useEffect(() => {
    const unsub = wsClient.on((event: WSEvent) => {
      if (event.type === 'progress') {
        setJobs((prev) => ({
          ...prev,
          [event.note_id]: { noteId: event.note_id, stage: event.stage, pct: STAGE_PCT[event.stage] ?? 50 },
        }))
      } else if (event.type === 'note_ready') {
        setJobs((prev) => { const n = { ...prev }; delete n[event.note_id]; return n })
        queryClient.invalidateQueries({ queryKey: ['notes'] })
        Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success)
      } else if (event.type === 'error') {
        setJobs((prev) => { const n = { ...prev }; delete n[event.note_id]; return n })
        Alert.alert('Processing failed', event.message)
      }
    })
    return unsub
  }, [queryClient])

  const handleImport = async () => {
    const trimmed = url.trim()
    if (!trimmed || loading) return
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light)
    setLoading(true)
    try {
      const result = await notesApi.import(trimmed)
      setJobs((prev) => ({ ...prev, [result.note_id]: { noteId: result.note_id, stage: 'queued', pct: 5 } }))
      setUrl('')
      queryClient.invalidateQueries({ queryKey: ['notes'] })
    } catch (e: unknown) {
      Alert.alert('Import failed', e instanceof Error ? e.message : 'Please try again')
    } finally {
      setLoading(false)
    }
  }

  const handlePaste = async () => {
    const text = await Clipboard.getStringAsync()
    if (text.startsWith('http')) { setUrl(text); Haptics.selectionAsync() }
  }

  const activeJobs = Object.values(jobs)

  return (
    <SafeAreaView style={styles.safe} edges={['top']}>
      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <ScrollView
          style={styles.scroll}
          contentContainerStyle={styles.content}
          keyboardShouldPersistTaps="handled"
        >
          {/* Header */}
          <Text style={styles.logo}>ReelMind</Text>
          <Text style={styles.headline}>Paste a video.{'\n'}Get structured notes.</Text>
          <Text style={styles.sub}>
            Or share any video from YouTube, TikTok, Instagram — it opens here automatically.
          </Text>

          {/* Input */}
          <View style={styles.inputWrapper}>
            <Ionicons name="link" size={18} color="#94a3b8" style={styles.inputIcon} />
            <TextInput
              style={styles.input}
              value={url}
              onChangeText={setUrl}
              placeholder="Paste a video URL…"
              placeholderTextColor="#94a3b8"
              autoCapitalize="none"
              autoCorrect={false}
              keyboardType="url"
              returnKeyType="go"
              onSubmitEditing={handleImport}
            />
            {url.length > 0 && (
              <Pressable onPress={() => setUrl('')} hitSlop={12}>
                <Ionicons name="close-circle" size={18} color="#cbd5e1" />
              </Pressable>
            )}
          </View>

          {/* Paste + Import buttons */}
          <View style={styles.buttonRow}>
            <Pressable style={styles.pasteBtn} onPress={handlePaste}>
              <Ionicons name="clipboard-outline" size={16} color="#4538d1" />
              <Text style={styles.pasteBtnText}>Paste URL</Text>
            </Pressable>
            <Pressable
              style={[styles.importBtn, (!url.trim() || loading) && styles.importBtnDisabled]}
              onPress={handleImport}
              disabled={!url.trim() || loading}
            >
              {loading ? (
                <Text style={styles.importBtnText}>Queuing…</Text>
              ) : (
                <>
                  <Text style={styles.importBtnText}>Import</Text>
                  <Ionicons name="arrow-forward" size={16} color="#fff" />
                </>
              )}
            </Pressable>
          </View>

          {/* Supported platforms */}
          <View style={styles.platforms}>
            {SUPPORTED.map((p) => (
              <View key={p} style={styles.platformChip}>
                <Text style={styles.platformText}>{p}</Text>
              </View>
            ))}
          </View>

          {/* Active jobs */}
          {activeJobs.length > 0 && (
            <View style={styles.jobsSection}>
              <Text style={styles.jobsSectionLabel}>Processing ({activeJobs.length})</Text>
              {activeJobs.map((job) => (
                <View key={job.noteId} style={styles.jobCard}>
                  <View style={styles.jobHeader}>
                    <View style={styles.pulseDot} />
                    <Text style={styles.jobStageLabel}>
                      {job.stage.replace(/_/g, ' ')}
                    </Text>
                    <Text style={styles.jobPct}>{job.pct}%</Text>
                  </View>
                  <View style={styles.progressTrack}>
                    <View style={[styles.progressFill, { width: `${job.pct}%` as any }]} />
                  </View>
                </View>
              ))}
            </View>
          )}

          {/* Feature grid */}
          <View style={styles.featureGrid}>
            {[
              { icon: '⚡', title: 'Under 60s', desc: 'From URL to structured note fast' },
              { icon: '🎯', title: 'Timestamps', desc: 'Key points link to the exact moment' },
              { icon: '🤖', title: 'AI Chat', desc: 'Ask questions about any note' },
            ].map((f) => (
              <View key={f.title} style={styles.featureCard}>
                <Text style={styles.featureIcon}>{f.icon}</Text>
                <Text style={styles.featureTitle}>{f.title}</Text>
                <Text style={styles.featureDesc}>{f.desc}</Text>
              </View>
            ))}
          </View>
        </ScrollView>
      </KeyboardAvoidingView>

      {/* Share Extension handler (appears as floating card) */}
      <ShareHandler />
    </SafeAreaView>
  )
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: '#f8fafc' },
  scroll: { flex: 1 },
  content: { padding: 24, paddingBottom: 40 },
  logo: { fontFamily: 'Syne-ExtraBold', fontSize: 22, color: '#4538d1', marginBottom: 12 },
  headline: { fontFamily: 'Syne-ExtraBold', fontSize: 28, color: '#0f172a', lineHeight: 34, marginBottom: 8 },
  sub: { fontFamily: 'DM-Sans', fontSize: 14, color: '#64748b', lineHeight: 20, marginBottom: 24 },
  inputWrapper: {
    flexDirection: 'row', alignItems: 'center', gap: 10,
    backgroundColor: '#fff', borderWidth: 1.5, borderColor: '#e2e8f0',
    borderRadius: 16, paddingHorizontal: 14, paddingVertical: 12, marginBottom: 12,
  },
  inputIcon: { flexShrink: 0 },
  input: { flex: 1, fontFamily: 'DM-Sans', fontSize: 14, color: '#0f172a' },
  buttonRow: { flexDirection: 'row', gap: 10, marginBottom: 20 },
  pasteBtn: {
    flex: 1, flexDirection: 'row', alignItems: 'center', justifyContent: 'center',
    gap: 6, paddingVertical: 12, borderRadius: 14,
    borderWidth: 1.5, borderColor: '#e0dcff', backgroundColor: '#f4f3ff',
  },
  pasteBtnText: { fontFamily: 'DM-Sans-Medium', fontSize: 14, color: '#4538d1' },
  importBtn: {
    flex: 1, flexDirection: 'row', alignItems: 'center', justifyContent: 'center',
    gap: 6, paddingVertical: 12, borderRadius: 14, backgroundColor: '#4538d1',
  },
  importBtnDisabled: { backgroundColor: '#c7c4e8' },
  importBtnText: { fontFamily: 'DM-Sans-Medium', fontSize: 14, color: '#fff' },
  platforms: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 28 },
  platformChip: { backgroundColor: '#f1f5f9', paddingHorizontal: 12, paddingVertical: 5, borderRadius: 100 },
  platformText: { fontFamily: 'DM-Sans', fontSize: 12, color: '#475569' },
  jobsSection: { marginBottom: 24 },
  jobsSectionLabel: { fontFamily: 'DM-Sans-Medium', fontSize: 13, color: '#475569', marginBottom: 10 },
  jobCard: {
    backgroundColor: '#fff', borderWidth: 1, borderColor: '#e2e8f0',
    borderRadius: 16, padding: 14, marginBottom: 8,
  },
  jobHeader: { flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 10 },
  pulseDot: { width: 8, height: 8, borderRadius: 4, backgroundColor: '#4538d1' },
  jobStageLabel: { flex: 1, fontFamily: 'DM-Sans-Medium', fontSize: 13, color: '#334155', textTransform: 'capitalize' },
  jobPct: { fontFamily: 'Syne-Bold', fontSize: 14, color: '#4538d1' },
  progressTrack: { height: 4, backgroundColor: '#f1f5f9', borderRadius: 2, overflow: 'hidden' },
  progressFill: { height: '100%', backgroundColor: '#4538d1', borderRadius: 2 },
  featureGrid: { flexDirection: 'row', gap: 10 },
  featureCard: {
    flex: 1, backgroundColor: '#fff', borderWidth: 1, borderColor: '#f1f5f9',
    borderRadius: 16, padding: 14, alignItems: 'center',
  },
  featureIcon: { fontSize: 22, marginBottom: 6 },
  featureTitle: { fontFamily: 'Syne-Bold', fontSize: 12, color: '#0f172a', marginBottom: 4, textAlign: 'center' },
  featureDesc: { fontFamily: 'DM-Sans', fontSize: 11, color: '#64748b', textAlign: 'center', lineHeight: 15 },
})
