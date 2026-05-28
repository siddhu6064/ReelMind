import { useState, useCallback } from 'react'
import {
  View, Text, Pressable, StyleSheet, FlatList,
  TextInput, Alert, ActivityIndicator, Modal,
} from 'react-native'
import { SafeAreaView } from 'react-native-safe-area-context'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Ionicons } from '@expo/vector-icons'
import { useRouter } from 'expo-router'
import * as Haptics from 'expo-haptics'
import { collectionsApi } from '@/lib/api'
import { track } from '@/lib/analytics'
import type { Collection } from '@reelmind/shared'

const FREE_COLLECTION_LIMIT = 3

function CollectionCard({
  collection,
  onDelete,
}: {
  collection: Collection
  onDelete: (id: string) => void
}) {
  const router = useRouter()

  const handleLongPress = () => {
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium)
    Alert.alert(
      'Delete collection?',
      `"${collection.name}" and its note links will be removed. Notes are not deleted.`,
      [
        { text: 'Cancel', style: 'cancel' },
        { text: 'Delete', style: 'destructive', onPress: () => onDelete(collection.id) },
      ]
    )
  }

  return (
    <Pressable
      onPress={() => {
        Haptics.selectionAsync()
        router.push(`/collection/${collection.id}`)
      }}
      onLongPress={handleLongPress}
      style={({ pressed }) => [styles.card, pressed && styles.cardPressed]}
    >
      <View style={styles.cardIcon}>
        <Ionicons name="folder" size={22} color="#4538d1" />
      </View>
      <View style={styles.cardBody}>
        <Text style={styles.cardName} numberOfLines={1}>{collection.name}</Text>
        <Text style={styles.cardCount}>
          {collection.note_ids?.length ?? 0} note{(collection.note_ids?.length ?? 0) !== 1 ? 's' : ''}
          {collection.is_smart_collection ? '  ·  Smart' : ''}
        </Text>
      </View>
      <Ionicons name="chevron-forward" size={16} color="#cbd5e1" />
    </Pressable>
  )
}

export default function CollectionsTab() {
  const queryClient = useQueryClient()
  const [showCreate, setShowCreate] = useState(false)
  const [newName, setNewName] = useState('')

  const { data, isLoading, refetch, isRefetching } = useQuery({
    queryKey: ['collections'],
    queryFn: () => collectionsApi.list(),
  })

  const collections = data?.collections ?? []
  const atLimit = collections.length >= FREE_COLLECTION_LIMIT

  const createMutation = useMutation({
    mutationFn: (name: string) => collectionsApi.create({ name }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['collections'] })
      setShowCreate(false)
      setNewName('')
      track.collectionCreated()
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success)
    },
    onError: (e: Error) => Alert.alert('Error', e.message),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => collectionsApi.delete(id),
    onMutate: (id) => {
      queryClient.setQueryData(['collections'], (old: typeof data) => ({
        ...old,
        collections: old?.collections.filter((c) => c.id !== id) ?? [],
      }))
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success)
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['collections'] }),
  })

  const handleCreate = useCallback(() => {
    const name = newName.trim()
    if (!name) return
    if (atLimit) {
      Alert.alert(
        'Upgrade to Pro',
        'Free plan allows up to 3 collections. Upgrade for unlimited.',
        [{ text: 'OK' }]
      )
      track.upgradeClicked('prompt')
      return
    }
    createMutation.mutate(name)
  }, [newName, atLimit, createMutation])

  return (
    <SafeAreaView style={styles.safe} edges={['top']}>
      {/* Header */}
      <View style={styles.header}>
        <Text style={styles.title}>Collections</Text>
        <Pressable
          style={[styles.createBtn, atLimit && styles.createBtnDim]}
          onPress={() => {
            Haptics.selectionAsync()
            setShowCreate(true)
          }}
        >
          <Ionicons name="add" size={18} color="#fff" />
        </Pressable>
      </View>

      {/* Usage pill */}
      {!isLoading && (
        <View style={styles.usagePill}>
          <Text style={styles.usageText}>
            {collections.length} / {FREE_COLLECTION_LIMIT} free collections used
          </Text>
          {atLimit && (
            <Text style={styles.atLimitText}>  ·  Upgrade for unlimited</Text>
          )}
        </View>
      )}

      {/* List */}
      {isLoading ? (
        <ActivityIndicator color="#4538d1" style={{ marginTop: 40 }} />
      ) : (
        <FlatList
          data={collections}
          keyExtractor={(c) => c.id}
          renderItem={({ item }) => (
            <CollectionCard
              collection={item}
              onDelete={(id) => deleteMutation.mutate(id)}
            />
          )}
          contentContainerStyle={styles.list}
          onRefresh={refetch}
          refreshing={isRefetching}
          ListEmptyComponent={
            <View style={styles.empty}>
              <Text style={styles.emptyEmoji}>📁</Text>
              <Text style={styles.emptyTitle}>No collections yet</Text>
              <Text style={styles.emptySub}>
                Tap + to create a collection and organise your notes.
              </Text>
              <Pressable
                style={styles.emptyBtn}
                onPress={() => setShowCreate(true)}
              >
                <Text style={styles.emptyBtnText}>Create first collection</Text>
              </Pressable>
            </View>
          }
        />
      )}

      {/* Create modal */}
      <Modal
        visible={showCreate}
        transparent
        animationType="slide"
        onRequestClose={() => setShowCreate(false)}
      >
        <Pressable
          style={styles.modalOverlay}
          onPress={() => setShowCreate(false)}
        >
          <Pressable style={styles.modalCard} onPress={() => {}}>
            <Text style={styles.modalTitle}>New collection</Text>
            <TextInput
              style={styles.modalInput}
              value={newName}
              onChangeText={setNewName}
              placeholder="Collection name…"
              placeholderTextColor="#94a3b8"
              autoFocus
              returnKeyType="done"
              onSubmitEditing={handleCreate}
              maxLength={60}
            />
            <View style={styles.modalActions}>
              <Pressable
                style={styles.cancelBtn}
                onPress={() => { setShowCreate(false); setNewName('') }}
              >
                <Text style={styles.cancelText}>Cancel</Text>
              </Pressable>
              <Pressable
                style={[styles.confirmBtn, !newName.trim() && styles.confirmBtnDim]}
                onPress={handleCreate}
                disabled={!newName.trim() || createMutation.isPending}
              >
                {createMutation.isPending
                  ? <ActivityIndicator color="#fff" size="small" />
                  : <Text style={styles.confirmText}>Create</Text>}
              </Pressable>
            </View>
          </Pressable>
        </Pressable>
      </Modal>
    </SafeAreaView>
  )
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: '#f8fafc' },
  header: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 20, paddingTop: 8, paddingBottom: 8 },
  title: { fontFamily: 'Syne-ExtraBold', fontSize: 26, color: '#0f172a' },
  createBtn: { width: 36, height: 36, borderRadius: 12, backgroundColor: '#4538d1', alignItems: 'center', justifyContent: 'center' },
  createBtnDim: { backgroundColor: '#c7c4e8' },
  usagePill: { flexDirection: 'row', marginHorizontal: 20, marginBottom: 12 },
  usageText: { fontFamily: 'DM-Sans', fontSize: 12, color: '#94a3b8' },
  atLimitText: { fontFamily: 'DM-Sans-Medium', fontSize: 12, color: '#f59e0b' },
  list: { paddingHorizontal: 20, paddingBottom: 24 },
  card: { flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: '#fff', borderRadius: 18, padding: 16, marginBottom: 10, borderWidth: 1, borderColor: '#f1f5f9' },
  cardPressed: { opacity: 0.9 },
  cardIcon: { width: 44, height: 44, borderRadius: 12, backgroundColor: '#eef2ff', alignItems: 'center', justifyContent: 'center' },
  cardBody: { flex: 1 },
  cardName: { fontFamily: 'Syne-Bold', fontSize: 15, color: '#0f172a', marginBottom: 2 },
  cardCount: { fontFamily: 'DM-Sans', fontSize: 12, color: '#64748b' },
  empty: { alignItems: 'center', paddingTop: 60, paddingHorizontal: 40 },
  emptyEmoji: { fontSize: 40, marginBottom: 12 },
  emptyTitle: { fontFamily: 'Syne-Bold', fontSize: 18, color: '#334155', marginBottom: 8 },
  emptySub: { fontFamily: 'DM-Sans', fontSize: 14, color: '#94a3b8', textAlign: 'center', lineHeight: 20, marginBottom: 20 },
  emptyBtn: { backgroundColor: '#4538d1', paddingHorizontal: 20, paddingVertical: 12, borderRadius: 14 },
  emptyBtnText: { fontFamily: 'DM-Sans-Medium', fontSize: 14, color: '#fff' },
  modalOverlay: { flex: 1, backgroundColor: 'rgba(0,0,0,0.4)', justifyContent: 'flex-end' },
  modalCard: { backgroundColor: '#fff', borderTopLeftRadius: 24, borderTopRightRadius: 24, padding: 24, paddingBottom: 40 },
  modalTitle: { fontFamily: 'Syne-Bold', fontSize: 18, color: '#0f172a', marginBottom: 16 },
  modalInput: { backgroundColor: '#f8fafc', borderWidth: 1.5, borderColor: '#e2e8f0', borderRadius: 14, paddingHorizontal: 16, paddingVertical: 12, fontFamily: 'DM-Sans', fontSize: 15, color: '#0f172a', marginBottom: 16 },
  modalActions: { flexDirection: 'row', gap: 10 },
  cancelBtn: { flex: 1, paddingVertical: 13, borderRadius: 14, borderWidth: 1, borderColor: '#e2e8f0', alignItems: 'center' },
  cancelText: { fontFamily: 'DM-Sans-Medium', fontSize: 14, color: '#64748b' },
  confirmBtn: { flex: 1, paddingVertical: 13, borderRadius: 14, backgroundColor: '#4538d1', alignItems: 'center' },
  confirmBtnDim: { backgroundColor: '#c7c4e8' },
  confirmText: { fontFamily: 'DM-Sans-Medium', fontSize: 14, color: '#fff' },
})
