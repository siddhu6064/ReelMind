import { useRef, useState, useCallback, forwardRef, useImperativeHandle } from 'react'
import {
  View, Text, TextInput, Pressable, StyleSheet,
  KeyboardAvoidingView, Platform, ScrollView, ActivityIndicator,
} from 'react-native'
import BottomSheet, { BottomSheetScrollView, BottomSheetTextInput } from '@gorhom/bottom-sheet'
import { Ionicons } from '@expo/vector-icons'
import * as Haptics from 'expo-haptics'
import { streamNoteChat } from '@/lib/api'

interface Message { role: 'user' | 'assistant'; content: string }

interface Props {
  noteId: string
  noteTitle?: string
}

export interface ChatBottomSheetRef {
  open: () => void
  close: () => void
}

const CHIPS = [
  'Summarise key takeaways',
  'What should I do this week?',
  'Explain the main concept',
  'Give me the action items',
]

const ChatBottomSheet = forwardRef<ChatBottomSheetRef, Props>(
  ({ noteId, noteTitle }, ref) => {
    const sheetRef = useRef<BottomSheet>(null)
    const scrollRef = useRef<ScrollView>(null)
    const abortRef = useRef<AbortController | null>(null)

    const [messages, setMessages] = useState<Message[]>([])
    const [input, setInput] = useState('')
    const [isStreaming, setIsStreaming] = useState(false)
    const [error, setError] = useState<string | null>(null)

    useImperativeHandle(ref, () => ({
      open: () => sheetRef.current?.snapToIndex(1),
      close: () => sheetRef.current?.close(),
    }))

    const sendMessage = useCallback(async (text: string) => {
      if (!text.trim() || isStreaming) return
      Haptics.selectionAsync()
      setError(null)

      const userMsg: Message = { role: 'user', content: text.trim() }
      setMessages((prev) => [...prev, userMsg])
      setInput('')
      setMessages((prev) => [...prev, { role: 'assistant', content: '' }])
      setIsStreaming(true)
      abortRef.current = new AbortController()

      try {
        const history = [...messages, userMsg].map((m) => ({ role: m.role, content: m.content }))
        await streamNoteChat(
          noteId, text.trim(), history,
          (token) => {
            setMessages((prev) => {
              const updated = [...prev]
              const last = updated[updated.length - 1]
              if (last?.role === 'assistant') {
                updated[updated.length - 1] = { ...last, content: last.content + token }
              }
              return updated
            })
            scrollRef.current?.scrollToEnd({ animated: false })
          },
          abortRef.current.signal,
        )
      } catch (e: unknown) {
        if (e instanceof Error && e.name === 'AbortError') return
        setError('Something went wrong. Please try again.')
        setMessages((prev) => prev.slice(0, -1))
      } finally {
        setIsStreaming(false)
      }
    }, [noteId, messages, isStreaming])

    return (
      <BottomSheet
        ref={sheetRef}
        index={-1}
        snapPoints={['55%', '90%']}
        enablePanDownToClose
        backgroundStyle={styles.sheetBg}
        handleIndicatorStyle={styles.handle}
        keyboardBehavior="interactive"
        keyboardBlurBehavior="restore"
      >
        {/* Header */}
        <View style={styles.header}>
          <Ionicons name="sparkles" size={16} color="#4538d1" />
          <Text style={styles.headerTitle} numberOfLines={1}>
            Ask about {noteTitle ? `"${noteTitle.slice(0, 28)}…"` : 'this note'}
          </Text>
          <Pressable onPress={() => sheetRef.current?.close()} hitSlop={12}>
            <Ionicons name="close" size={20} color="#94a3b8" />
          </Pressable>
        </View>

        {/* Messages */}
        <BottomSheetScrollView
          ref={scrollRef as any}
          contentContainerStyle={styles.messagesContent}
        >
          {messages.length === 0 && (
            <View style={styles.emptyChat}>
              <Text style={styles.emptyChatText}>Ask anything about this video</Text>
              <View style={styles.chips}>
                {CHIPS.map((chip) => (
                  <Pressable key={chip} style={styles.chip} onPress={() => sendMessage(chip)}>
                    <Text style={styles.chipText}>{chip}</Text>
                  </Pressable>
                ))}
              </View>
            </View>
          )}

          {messages.map((msg, i) => (
            <View key={i} style={[styles.bubble, msg.role === 'user' ? styles.userBubble : styles.aiBubble]}>
              {msg.content ? (
                <Text style={[styles.bubbleText, msg.role === 'user' && styles.userBubbleText]}>
                  {msg.content}
                </Text>
              ) : isStreaming && i === messages.length - 1 ? (
                <View style={styles.typingDots}>
                  <View style={styles.dot} />
                  <View style={[styles.dot, styles.dot2]} />
                  <View style={[styles.dot, styles.dot3]} />
                </View>
              ) : null}
            </View>
          ))}

          {error && <Text style={styles.errorText}>{error}</Text>}
        </BottomSheetScrollView>

        {/* Input */}
        <View style={styles.inputRow}>
          <BottomSheetTextInput
            style={styles.input}
            value={input}
            onChangeText={setInput}
            placeholder="Ask a question…"
            placeholderTextColor="#94a3b8"
            multiline
            editable={!isStreaming}
            onSubmitEditing={() => sendMessage(input)}
            blurOnSubmit={false}
          />
          <Pressable
            onPress={() => sendMessage(input)}
            disabled={!input.trim() || isStreaming}
            style={[styles.sendBtn, (!input.trim() || isStreaming) && styles.sendBtnDisabled]}
          >
            {isStreaming
              ? <ActivityIndicator color="#fff" size="small" />
              : <Ionicons name="arrow-up" size={18} color="#fff" />}
          </Pressable>
        </View>
      </BottomSheet>
    )
  }
)

ChatBottomSheet.displayName = 'ChatBottomSheet'
export default ChatBottomSheet

const styles = StyleSheet.create({
  sheetBg: { backgroundColor: '#fff', borderRadius: 24 },
  handle: { backgroundColor: '#e2e8f0', width: 36 },
  header: { flexDirection: 'row', alignItems: 'center', gap: 8, paddingHorizontal: 16, paddingBottom: 12, borderBottomWidth: 1, borderBottomColor: '#f1f5f9' },
  headerTitle: { flex: 1, fontFamily: 'DM-Sans-Medium', fontSize: 14, color: '#334155' },
  messagesContent: { padding: 16, paddingBottom: 8 },
  emptyChat: { alignItems: 'center', paddingTop: 24, paddingBottom: 16 },
  emptyChatText: { fontFamily: 'DM-Sans', fontSize: 14, color: '#94a3b8', marginBottom: 16 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, justifyContent: 'center' },
  chip: { backgroundColor: '#eef2ff', paddingHorizontal: 14, paddingVertical: 8, borderRadius: 100, borderWidth: 1, borderColor: '#e0e7ff' },
  chipText: { fontFamily: 'DM-Sans-Medium', fontSize: 12, color: '#4538d1' },
  bubble: { maxWidth: '85%', borderRadius: 18, paddingHorizontal: 14, paddingVertical: 10, marginBottom: 8 },
  userBubble: { backgroundColor: '#4538d1', alignSelf: 'flex-end', borderBottomRightRadius: 4 },
  aiBubble: { backgroundColor: '#f8fafc', borderWidth: 1, borderColor: '#f1f5f9', alignSelf: 'flex-start', borderBottomLeftRadius: 4 },
  bubbleText: { fontFamily: 'DM-Sans', fontSize: 14, color: '#334155', lineHeight: 20 },
  userBubbleText: { color: '#fff' },
  typingDots: { flexDirection: 'row', gap: 4, paddingVertical: 4 },
  dot: { width: 6, height: 6, borderRadius: 3, backgroundColor: '#94a3b8' },
  dot2: { opacity: 0.7 },
  dot3: { opacity: 0.4 },
  errorText: { fontFamily: 'DM-Sans', fontSize: 12, color: '#ef4444', textAlign: 'center', marginTop: 8 },
  inputRow: { flexDirection: 'row', alignItems: 'flex-end', gap: 10, paddingHorizontal: 16, paddingTop: 12, paddingBottom: Platform.OS === 'ios' ? 28 : 16, borderTopWidth: 1, borderTopColor: '#f1f5f9' },
  input: { flex: 1, fontFamily: 'DM-Sans', fontSize: 14, color: '#0f172a', backgroundColor: '#f8fafc', borderWidth: 1, borderColor: '#e2e8f0', borderRadius: 14, paddingHorizontal: 14, paddingVertical: 10, maxHeight: 100 },
  sendBtn: { width: 38, height: 38, borderRadius: 12, backgroundColor: '#4538d1', alignItems: 'center', justifyContent: 'center' },
  sendBtnDisabled: { backgroundColor: '#c7c4e8' },
})
