import { useRef, useState, useCallback } from 'react'
import {
  View, Text, TextInput, Pressable, StyleSheet,
  ScrollView, ActivityIndicator, KeyboardAvoidingView, Platform,
} from 'react-native'
import { SafeAreaView } from 'react-native-safe-area-context'
import { Ionicons } from '@expo/vector-icons'
import { useQuery } from '@tanstack/react-query'
import * as Haptics from 'expo-haptics'
import { usersApi, streamNoteChat } from '@/lib/api'

interface Message { role: 'user' | 'assistant'; content: string }

const CHIPS = [
  'What have I saved about productivity?',
  'Summarise my finance notes',
  'What actions am I meaning to take?',
  'Find notes on building habits',
]

export default function ChatTab() {
  const { data: me } = useQuery({ queryKey: ['me'], queryFn: usersApi.me })
  const isPro = me?.tier === 'pro'

  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [isStreaming, setIsStreaming] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const scrollRef = useRef<ScrollView>(null)
  const abortRef = useRef<AbortController | null>(null)

  const sendMessage = useCallback(async (text: string) => {
    if (!text.trim() || isStreaming || !isPro) return
    Haptics.selectionAsync()
    setError(null)
    const userMsg: Message = { role: 'user', content: text.trim() }
    setMessages((prev) => [...prev, userMsg, { role: 'assistant', content: '' }])
    setInput('')
    setIsStreaming(true)
    abortRef.current = new AbortController()

    try {
      const BASE = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000'
      const history = [...messages, userMsg].map((m) => ({ role: m.role, content: m.content }))
      const { setMobileTokenGetter: _, ...rest } = await import('@/lib/api')
      // Use library chat endpoint
      const token = null // retrieved by api module
      const resp = await fetch(`${BASE}/api/v1/chat/library`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text.trim(), history }),
        signal: abortRef.current.signal,
      })
      if (!resp.ok || !resp.body) throw new Error('Chat failed')
      const reader = resp.body.getReader()
      const decoder = new TextDecoder()
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        const chunk = decoder.decode(value, { stream: true })
        for (const line of chunk.split('\n')) {
          if (!line.startsWith('data: ')) continue
          const data = line.slice(6).trim()
          if (data === '[DONE]') { setIsStreaming(false); return }
          try {
            const p = JSON.parse(data)
            if (p.token) {
              setMessages((prev) => {
                const updated = [...prev]
                const last = updated[updated.length - 1]
                if (last?.role === 'assistant') updated[updated.length - 1] = { ...last, content: last.content + p.token }
                return updated
              })
              scrollRef.current?.scrollToEnd({ animated: false })
            }
          } catch {}
        }
      }
    } catch (e: unknown) {
      if (e instanceof Error && e.name === 'AbortError') return
      setError('Something went wrong. Try again.')
      setMessages((prev) => prev.slice(0, -1))
    } finally {
      setIsStreaming(false)
    }
  }, [messages, isStreaming, isPro])

  if (!isPro) {
    return (
      <SafeAreaView style={styles.safe} edges={['top']}>
        <View style={styles.gateContainer}>
          <Text style={styles.gateLock}>🔒</Text>
          <Text style={styles.gateTitle}>Library Chat is Pro</Text>
          <Text style={styles.gateDesc}>
            Ask questions across your entire note library. ReelMind finds the most relevant notes and synthesises an answer.
          </Text>
          <Pressable style={styles.upgradeBtn} onPress={() => {}}>
            <Text style={styles.upgradeBtnText}>Upgrade to Pro — $9.99/mo</Text>
          </Pressable>
        </View>
      </SafeAreaView>
    )
  }

  return (
    <SafeAreaView style={styles.safe} edges={['top']}>
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined} keyboardVerticalOffset={90}>
        {/* Header */}
        <View style={styles.header}>
          <Text style={styles.headerTitle}>Library Chat</Text>
          <View style={styles.proBadge}><Text style={styles.proBadgeText}>PRO</Text></View>
        </View>

        {/* Messages */}
        <ScrollView ref={scrollRef} style={styles.messages} contentContainerStyle={styles.messagesContent}>
          {messages.length === 0 && (
            <View style={styles.emptyChat}>
              <Text style={styles.emptyEmoji}>✨</Text>
              <Text style={styles.emptyTitle}>Ask your library anything</Text>
              <View style={styles.chips}>
                {CHIPS.map((c) => (
                  <Pressable key={c} style={styles.chip} onPress={() => sendMessage(c)}>
                    <Text style={styles.chipText}>{c}</Text>
                  </Pressable>
                ))}
              </View>
            </View>
          )}
          {messages.map((m, i) => (
            <View key={i} style={[styles.bubble, m.role === 'user' ? styles.userBubble : styles.aiBubble]}>
              {m.content ? (
                <Text style={[styles.bubbleText, m.role === 'user' && styles.userText]}>{m.content}</Text>
              ) : isStreaming && i === messages.length - 1 ? (
                <ActivityIndicator color="#94a3b8" size="small" />
              ) : null}
            </View>
          ))}
          {error && <Text style={styles.errorText}>{error}</Text>}
        </ScrollView>

        {/* Input */}
        <View style={styles.inputRow}>
          <TextInput
            style={styles.input}
            value={input}
            onChangeText={setInput}
            placeholder="Ask across your library…"
            placeholderTextColor="#94a3b8"
            multiline
            editable={!isStreaming}
          />
          <Pressable style={[styles.sendBtn, (!input.trim() || isStreaming) && styles.sendDisabled]}
            onPress={() => sendMessage(input)} disabled={!input.trim() || isStreaming}>
            {isStreaming ? <ActivityIndicator color="#fff" size="small" /> : <Ionicons name="arrow-up" size={18} color="#fff" />}
          </Pressable>
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  )
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: '#f8fafc' },
  gateContainer: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 32 },
  gateLock: { fontSize: 40, marginBottom: 16 },
  gateTitle: { fontFamily: 'Syne-ExtraBold', fontSize: 22, color: '#0f172a', marginBottom: 10, textAlign: 'center' },
  gateDesc: { fontFamily: 'DM-Sans', fontSize: 14, color: '#64748b', textAlign: 'center', lineHeight: 20, marginBottom: 24 },
  upgradeBtn: { backgroundColor: '#4538d1', paddingHorizontal: 24, paddingVertical: 14, borderRadius: 16 },
  upgradeBtnText: { fontFamily: 'Syne-Bold', fontSize: 15, color: '#fff' },
  header: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingHorizontal: 20, paddingVertical: 14 },
  headerTitle: { fontFamily: 'Syne-ExtraBold', fontSize: 22, color: '#0f172a', flex: 1 },
  proBadge: { backgroundColor: '#eef2ff', paddingHorizontal: 10, paddingVertical: 4, borderRadius: 100 },
  proBadgeText: { fontFamily: 'Syne-Bold', fontSize: 11, color: '#4538d1' },
  messages: { flex: 1 },
  messagesContent: { padding: 20, paddingBottom: 8 },
  emptyChat: { alignItems: 'center', paddingTop: 20 },
  emptyEmoji: { fontSize: 36, marginBottom: 12 },
  emptyTitle: { fontFamily: 'DM-Sans-Medium', fontSize: 16, color: '#64748b', marginBottom: 20 },
  chips: { gap: 10, width: '100%' },
  chip: { backgroundColor: '#fff', paddingHorizontal: 16, paddingVertical: 12, borderRadius: 14, borderWidth: 1, borderColor: '#e2e8f0' },
  chipText: { fontFamily: 'DM-Sans-Medium', fontSize: 13, color: '#334155' },
  bubble: { maxWidth: '85%', borderRadius: 18, paddingHorizontal: 14, paddingVertical: 10, marginBottom: 8 },
  userBubble: { backgroundColor: '#4538d1', alignSelf: 'flex-end', borderBottomRightRadius: 4 },
  aiBubble: { backgroundColor: '#fff', borderWidth: 1, borderColor: '#f1f5f9', alignSelf: 'flex-start', borderBottomLeftRadius: 4 },
  bubbleText: { fontFamily: 'DM-Sans', fontSize: 14, color: '#334155', lineHeight: 20 },
  userText: { color: '#fff' },
  errorText: { fontFamily: 'DM-Sans', fontSize: 12, color: '#ef4444', textAlign: 'center', marginTop: 8 },
  inputRow: { flexDirection: 'row', alignItems: 'flex-end', gap: 10, paddingHorizontal: 16, paddingTop: 12, paddingBottom: Platform.OS === 'ios' ? 28 : 16, borderTopWidth: 1, borderTopColor: '#f1f5f9', backgroundColor: '#fff' },
  input: { flex: 1, fontFamily: 'DM-Sans', fontSize: 14, color: '#0f172a', backgroundColor: '#f8fafc', borderWidth: 1, borderColor: '#e2e8f0', borderRadius: 14, paddingHorizontal: 14, paddingVertical: 10, maxHeight: 100 },
  sendBtn: { width: 38, height: 38, borderRadius: 12, backgroundColor: '#4538d1', alignItems: 'center', justifyContent: 'center' },
  sendDisabled: { backgroundColor: '#c7c4e8' },
})
