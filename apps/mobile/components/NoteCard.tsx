import { View, Text, Image, Pressable, StyleSheet, Alert } from 'react-native'
import { useRouter } from 'expo-router'
import * as Haptics from 'expo-haptics'
import type { NoteListItem } from '@reelmind/shared'

const PLATFORM_COLORS: Record<string, string> = {
  youtube: '#ff0000', instagram: '#e1306c', tiktok: '#000000',
  twitter: '#1da1f2', facebook: '#1877f2', unknown: '#64748b',
}
const PLATFORM_LABELS: Record<string, string> = {
  youtube: 'YouTube', instagram: 'Instagram', tiktok: 'TikTok',
  twitter: 'Twitter/X', facebook: 'Facebook', unknown: 'Video',
}

function formatDate(iso: string): string {
  const d = new Date(iso)
  const now = new Date()
  const diff = Math.floor((now.getTime() - d.getTime()) / 86400000)
  if (diff === 0) return 'Today'
  if (diff === 1) return 'Yesterday'
  if (diff < 7) return `${diff}d ago`
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
}

interface Props {
  note: NoteListItem
  onDelete?: (id: string) => void
}

export default function NoteCard({ note, onDelete }: Props) {
  const router = useRouter()
  const platformColor = PLATFORM_COLORS[note.platform] ?? '#64748b'
  const platformLabel = PLATFORM_LABELS[note.platform] ?? 'Video'

  const handlePress = () => {
    Haptics.selectionAsync()
    router.push(`/note/${note.id}`)
  }

  const handleLongPress = () => {
    if (!onDelete) return
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium)
    Alert.alert(
      'Delete note?',
      `"${note.title.slice(0, 50)}" will be permanently deleted.`,
      [
        { text: 'Cancel', style: 'cancel' },
        { text: 'Delete', style: 'destructive', onPress: () => onDelete(note.id) },
      ]
    )
  }

  return (
    <Pressable
      onPress={handlePress}
      onLongPress={handleLongPress}
      style={({ pressed }) => [styles.card, pressed && styles.cardPressed]}
    >
      {/* Thumbnail */}
      <View style={styles.thumbnailWrapper}>
        {note.thumbnail_url ? (
          <Image source={{ uri: note.thumbnail_url }} style={styles.thumbnail} resizeMode="cover" />
        ) : (
          <View style={[styles.thumbnailPlaceholder, { backgroundColor: `${platformColor}22` }]}>
            <Text style={[styles.thumbnailInitial, { color: platformColor }]}>
              {platformLabel[0]}
            </Text>
          </View>
        )}
        {/* Platform badge */}
        <View style={[styles.platformBadge, { backgroundColor: platformColor }]}>
          <Text style={styles.platformBadgeText}>{platformLabel}</Text>
        </View>
        {/* Duration */}
        {note.duration_formatted && (
          <View style={styles.durationBadge}>
            <Text style={styles.durationText}>{note.duration_formatted}</Text>
          </View>
        )}
      </View>

      {/* Content */}
      <View style={styles.content}>
        <Text style={styles.title} numberOfLines={2}>
          {note.title || 'Processing…'}
        </Text>
        {note.tldr ? (
          <Text style={styles.tldr} numberOfLines={2}>{note.tldr}</Text>
        ) : null}

        {/* Tags */}
        {note.tags.length > 0 && (
          <View style={styles.tags}>
            {note.tags.slice(0, 3).map((tag) => (
              <View key={tag} style={styles.tag}>
                <Text style={styles.tagText}>{tag}</Text>
              </View>
            ))}
          </View>
        )}

        <Text style={styles.date}>{formatDate(note.created_at)}</Text>
      </View>
    </Pressable>
  )
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: '#fff',
    borderRadius: 20,
    overflow: 'hidden',
    marginBottom: 14,
    borderWidth: 1,
    borderColor: '#f1f5f9',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.06,
    shadowRadius: 8,
    elevation: 3,
  },
  cardPressed: { opacity: 0.92, transform: [{ scale: 0.99 }] },
  thumbnailWrapper: { position: 'relative', aspectRatio: 16 / 9, backgroundColor: '#f8fafc' },
  thumbnail: { width: '100%', height: '100%' },
  thumbnailPlaceholder: {
    flex: 1, alignItems: 'center', justifyContent: 'center',
  },
  thumbnailInitial: { fontSize: 28, fontFamily: 'Syne-ExtraBold' },
  platformBadge: {
    position: 'absolute', top: 8, left: 8,
    paddingHorizontal: 8, paddingVertical: 3, borderRadius: 100,
  },
  platformBadgeText: { color: '#fff', fontSize: 10, fontFamily: 'DM-Sans-Medium' },
  durationBadge: {
    position: 'absolute', bottom: 8, right: 8,
    backgroundColor: 'rgba(0,0,0,0.7)', paddingHorizontal: 6, paddingVertical: 2, borderRadius: 5,
  },
  durationText: { color: '#fff', fontSize: 11, fontFamily: 'DM-Sans-Medium' },
  content: { padding: 14 },
  title: { fontFamily: 'Syne-Bold', fontSize: 15, color: '#0f172a', lineHeight: 20, marginBottom: 5 },
  tldr: { fontFamily: 'DM-Sans', fontSize: 13, color: '#64748b', lineHeight: 18, marginBottom: 10 },
  tags: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 10 },
  tag: { backgroundColor: '#eef2ff', paddingHorizontal: 8, paddingVertical: 3, borderRadius: 100 },
  tagText: { fontFamily: 'DM-Sans-Medium', fontSize: 11, color: '#4538d1' },
  date: { fontFamily: 'DM-Sans', fontSize: 12, color: '#94a3b8' },
})
