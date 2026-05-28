import { useState, useCallback, useEffect } from 'react'
import {
  View, Text, TextInput, StyleSheet, ActivityIndicator, Pressable,
} from 'react-native'
import { FlashList } from '@shopify/flash-list'
import { SafeAreaView } from 'react-native-safe-area-context'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Ionicons } from '@expo/vector-icons'
import * as Haptics from 'expo-haptics'
import { notesApi } from '@/lib/api'
import { getCachedNotes, cacheNotes, removeNoteFromCache } from '@/lib/storage'
import NoteCard from '@/components/NoteCard'
import type { NoteListItem } from '@reelmind/shared'

function SkeletonCard() {
  return (
    <View style={skStyles.card}>
      <View style={skStyles.thumb} />
      <View style={skStyles.body}>
        <View style={[skStyles.line, { width: '80%' }]} />
        <View style={[skStyles.line, { width: '100%', height: 10 }]} />
        <View style={[skStyles.line, { width: '60%', height: 10 }]} />
      </View>
    </View>
  )
}

const skStyles = StyleSheet.create({
  card: { backgroundColor: '#fff', borderRadius: 20, marginBottom: 14, overflow: 'hidden', borderWidth: 1, borderColor: '#f1f5f9' },
  thumb: { aspectRatio: 16 / 9, backgroundColor: '#f1f5f9' },
  body: { padding: 14, gap: 8 },
  line: { height: 14, backgroundColor: '#f1f5f9', borderRadius: 6 },
})

export default function LibraryTab() {
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [isOffline, setIsOffline] = useState(false)
  const [cachedNotes, setCachedNotes] = useState<NoteListItem[]>([])
  const [page, setPage] = useState(1)
  const [allNotes, setAllNotes] = useState<NoteListItem[]>([])
  const [hasMore, setHasMore] = useState(true)

  // Load cache on mount
  useEffect(() => {
    getCachedNotes().then((c) => { if (c) setCachedNotes(c.notes) })
  }, [])

  const { data, isLoading, refetch, isRefetching, isError } = useQuery({
    queryKey: ['notes', page],
    queryFn: () => notesApi.list({ page, page_size: 20, sort: 'newest' }),
    onSuccess: (d) => {
      if (page === 1) {
        setAllNotes(d.notes)
        cacheNotes(d.notes)
      } else {
        setAllNotes((prev) => [...prev, ...d.notes])
      }
      setHasMore(page * 20 < d.total)
      setIsOffline(false)
    },
    onError: () => setIsOffline(true),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => notesApi.delete(id),
    onMutate: (id) => {
      setAllNotes((prev) => prev.filter((n) => n.id !== id))
      removeNoteFromCache(id)
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success)
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['notes'] }),
  })

  const handleRefresh = useCallback(() => {
    setPage(1)
    refetch()
  }, [refetch])

  const handleEndReached = () => {
    if (!isLoading && hasMore) setPage((p) => p + 1)
  }

  // Filter for search
  const displayNotes = search
    ? allNotes.filter(
        (n) =>
          n.title.toLowerCase().includes(search.toLowerCase()) ||
          n.tags.some((t) => t.includes(search.toLowerCase()))
      )
    : allNotes

  // Show cached notes when offline
  const showNotes = isOffline && displayNotes.length === 0 ? cachedNotes : displayNotes

  return (
    <SafeAreaView style={styles.safe} edges={['top']}>
      {/* Header */}
      <View style={styles.header}>
        <Text style={styles.title}>Library</Text>
        {isOffline && (
          <View style={styles.offlineBadge}>
            <Ionicons name="cloud-offline-outline" size={12} color="#92400e" />
            <Text style={styles.offlineText}>Offline</Text>
          </View>
        )}
      </View>

      {/* Search */}
      <View style={styles.searchWrapper}>
        <Ionicons name="search" size={16} color="#94a3b8" />
        <TextInput
          style={styles.searchInput}
          value={search}
          onChangeText={setSearch}
          placeholder="Search by title or tag…"
          placeholderTextColor="#94a3b8"
          returnKeyType="search"
          clearButtonMode="while-editing"
        />
      </View>

      {/* List */}
      {isLoading && page === 1 ? (
        <View style={styles.listContent}>
          {Array.from({ length: 4 }).map((_, i) => <SkeletonCard key={i} />)}
        </View>
      ) : (
        <FlashList
          data={showNotes}
          renderItem={({ item }) => (
            <NoteCard note={item} onDelete={(id) => deleteMutation.mutate(id)} />
          )}
          estimatedItemSize={320}
          keyExtractor={(item) => item.id}
          contentContainerStyle={styles.listContent}
          onRefresh={handleRefresh}
          refreshing={isRefetching}
          onEndReached={handleEndReached}
          onEndReachedThreshold={0.5}
          ListFooterComponent={
            isLoading && page > 1 ? (
              <ActivityIndicator color="#4538d1" style={{ marginVertical: 16 }} />
            ) : null
          }
          ListEmptyComponent={
            <View style={styles.emptyState}>
              <Text style={styles.emptyEmoji}>{search ? '🔍' : '📚'}</Text>
              <Text style={styles.emptyTitle}>
                {search ? 'No results' : isOffline ? 'No cached notes' : 'Library is empty'}
              </Text>
              <Text style={styles.emptyDesc}>
                {search
                  ? 'Try a different search term'
                  : 'Import a video from the Import tab to get started'}
              </Text>
            </View>
          }
        />
      )}
    </SafeAreaView>
  )
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: '#f8fafc' },
  header: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 20, paddingTop: 8, paddingBottom: 12 },
  title: { fontFamily: 'Syne-ExtraBold', fontSize: 26, color: '#0f172a' },
  offlineBadge: { flexDirection: 'row', alignItems: 'center', gap: 4, backgroundColor: '#fef3c7', paddingHorizontal: 10, paddingVertical: 4, borderRadius: 100 },
  offlineText: { fontFamily: 'DM-Sans-Medium', fontSize: 11, color: '#92400e' },
  searchWrapper: { flexDirection: 'row', alignItems: 'center', gap: 10, backgroundColor: '#fff', borderWidth: 1, borderColor: '#e2e8f0', borderRadius: 14, paddingHorizontal: 14, paddingVertical: 10, marginHorizontal: 20, marginBottom: 16 },
  searchInput: { flex: 1, fontFamily: 'DM-Sans', fontSize: 14, color: '#0f172a' },
  listContent: { paddingHorizontal: 20, paddingBottom: 20 },
  emptyState: { alignItems: 'center', paddingTop: 60, paddingHorizontal: 40 },
  emptyEmoji: { fontSize: 40, marginBottom: 12 },
  emptyTitle: { fontFamily: 'Syne-Bold', fontSize: 18, color: '#334155', marginBottom: 8, textAlign: 'center' },
  emptyDesc: { fontFamily: 'DM-Sans', fontSize: 14, color: '#94a3b8', textAlign: 'center', lineHeight: 20 },
})
