import { View, Text, StyleSheet, Pressable, FlatList, ActivityIndicator, Alert } from 'react-native'
import { SafeAreaView } from 'react-native-safe-area-context'
import { useLocalSearchParams, useRouter } from 'expo-router'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Ionicons } from '@expo/vector-icons'
import * as Haptics from 'expo-haptics'
import { collectionsApi, notesApi } from '@/lib/api'
import NoteCard from '@/components/NoteCard'

export default function CollectionDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>()
  const router = useRouter()
  const queryClient = useQueryClient()

  const { data: collection, isLoading } = useQuery({
    queryKey: ['collection', id],
    queryFn: () => collectionsApi.get(id!),
    enabled: !!id,
  })

  const noteIds = collection?.note_ids ?? []

  const { data: notesData, isLoading: notesLoading } = useQuery({
    queryKey: ['collection-notes', id],
    queryFn: async () => {
      const results = await Promise.all(noteIds.map((nid) => notesApi.get(nid)))
      return results
    },
    enabled: noteIds.length > 0,
  })

  const removeNoteMutation = useMutation({
    mutationFn: (noteId: string) => collectionsApi.removeNote(id!, noteId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['collection', id] })
      queryClient.invalidateQueries({ queryKey: ['collection-notes', id] })
    },
  })

  const handleRemoveNote = (noteId: string) => {
    Alert.alert(
      'Remove from collection?',
      'The note will not be deleted — only removed from this collection.',
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Remove',
          style: 'destructive',
          onPress: () => removeNoteMutation.mutate(noteId),
        },
      ]
    )
  }

  if (isLoading) {
    return (
      <SafeAreaView style={styles.safe}>
        <ActivityIndicator color="#4538d1" style={{ marginTop: 40 }} />
      </SafeAreaView>
    )
  }

  if (!collection) {
    return (
      <SafeAreaView style={styles.safe}>
        <View style={styles.errorContainer}>
          <Text style={styles.errorText}>Collection not found</Text>
          <Pressable onPress={() => router.back()} style={styles.backBtn}>
            <Text style={styles.backBtnText}>← Go back</Text>
          </Pressable>
        </View>
      </SafeAreaView>
    )
  }

  const notes = notesData ?? []

  return (
    <SafeAreaView style={styles.safe} edges={['top']}>
      {/* Topbar */}
      <View style={styles.topbar}>
        <Pressable onPress={() => router.back()} style={styles.backIconBtn} hitSlop={12}>
          <Ionicons name="arrow-back" size={20} color="#334155" />
        </Pressable>
        <Text style={styles.topbarTitle} numberOfLines={1}>{collection.name}</Text>
        <View style={{ width: 36 }} />
      </View>

      {/* Stats */}
      <View style={styles.stats}>
        <View style={styles.statChip}>
          <Text style={styles.statText}>{noteIds.length} notes</Text>
        </View>
        {collection.is_smart_collection && (
          <View style={[styles.statChip, styles.smartChip]}>
            <Ionicons name="sparkles" size={12} color="#4538d1" />
            <Text style={[styles.statText, { color: '#4538d1' }]}>Smart</Text>
          </View>
        )}
      </View>

      {/* Notes */}
      {notesLoading ? (
        <ActivityIndicator color="#4538d1" style={{ marginTop: 32 }} />
      ) : (
        <FlatList
          data={notes}
          keyExtractor={(n) => n.id}
          renderItem={({ item }) => (
            <View>
              <NoteCard note={item} />
              <Pressable
                style={styles.removeBtn}
                onPress={() => handleRemoveNote(item.id)}
              >
                <Ionicons name="remove-circle-outline" size={14} color="#94a3b8" />
                <Text style={styles.removeBtnText}>Remove from collection</Text>
              </Pressable>
            </View>
          )}
          contentContainerStyle={styles.list}
          ListEmptyComponent={
            <View style={styles.empty}>
              <Text style={styles.emptyText}>No notes in this collection yet.</Text>
              <Text style={styles.emptySub}>
                Long-press any note in your library and choose "Add to collection".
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
  topbar: { flexDirection: 'row', alignItems: 'center', paddingHorizontal: 20, paddingVertical: 12 },
  backIconBtn: { width: 36, height: 36, borderRadius: 10, backgroundColor: '#f1f5f9', alignItems: 'center', justifyContent: 'center' },
  topbarTitle: { flex: 1, fontFamily: 'Syne-Bold', fontSize: 17, color: '#0f172a', textAlign: 'center', marginHorizontal: 8 },
  stats: { flexDirection: 'row', gap: 8, paddingHorizontal: 20, marginBottom: 12 },
  statChip: { flexDirection: 'row', alignItems: 'center', gap: 4, backgroundColor: '#f1f5f9', paddingHorizontal: 10, paddingVertical: 4, borderRadius: 100 },
  smartChip: { backgroundColor: '#eef2ff' },
  statText: { fontFamily: 'DM-Sans-Medium', fontSize: 12, color: '#475569' },
  list: { paddingHorizontal: 20, paddingBottom: 24 },
  removeBtn: { flexDirection: 'row', alignItems: 'center', gap: 5, paddingHorizontal: 4, paddingBottom: 14, marginTop: -10 },
  removeBtnText: { fontFamily: 'DM-Sans', fontSize: 12, color: '#94a3b8' },
  empty: { alignItems: 'center', paddingTop: 60, paddingHorizontal: 40 },
  emptyText: { fontFamily: 'Syne-Bold', fontSize: 16, color: '#334155', marginBottom: 8, textAlign: 'center' },
  emptySub: { fontFamily: 'DM-Sans', fontSize: 13, color: '#94a3b8', textAlign: 'center', lineHeight: 18 },
  errorContainer: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24 },
  errorText: { fontFamily: 'DM-Sans', fontSize: 16, color: '#64748b', marginBottom: 12 },
  backBtn: { paddingHorizontal: 16, paddingVertical: 10, borderRadius: 12, backgroundColor: '#f1f5f9' },
  backBtnText: { fontFamily: 'DM-Sans-Medium', fontSize: 14, color: '#4538d1' },
})
