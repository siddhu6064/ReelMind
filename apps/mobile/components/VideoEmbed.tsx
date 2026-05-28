/**
 * VideoEmbed — inline YouTube player for note detail screen.
 * For non-YouTube platforms, shows a thumbnail + tap-to-open button.
 * Matches web VideoEmbed.tsx functionality on mobile.
 */
import { useState } from 'react'
import { View, Text, Pressable, StyleSheet, Linking, Image } from 'react-native'
import { WebView } from 'react-native-webview'
import { Ionicons } from '@expo/vector-icons'

interface Props {
  sourceUrl: string
  platform: string
  thumbnailUrl?: string | null
  seekTo?: number     // seconds — jump to timestamp on load
  title?: string
}

function getYouTubeId(url: string): string | null {
  const m = url.match(/(?:v=|youtu\.be\/)([A-Za-z0-9_-]{11})/)
  return m ? m[1] : null
}

function buildEmbedUrl(platform: string, url: string, seekTo?: number): string | null {
  if (platform === 'youtube') {
    const id = getYouTubeId(url)
    if (!id) return null
    const t = seekTo && seekTo > 0 ? `&start=${Math.floor(seekTo)}` : ''
    return `https://www.youtube.com/embed/${id}?autoplay=1${t}&rel=0&modestbranding=1`
  }
  return null
}

const PLATFORM_COLORS: Record<string, string> = {
  youtube: '#ff0000', instagram: '#e1306c', tiktok: '#000',
  twitter: '#1da1f2', facebook: '#1877f2',
}
const PLATFORM_LABELS: Record<string, string> = {
  youtube: 'YouTube', instagram: 'Instagram', tiktok: 'TikTok',
  twitter: 'Twitter/X', facebook: 'Facebook',
}

export default function VideoEmbed({ sourceUrl, platform, thumbnailUrl, seekTo, title }: Props) {
  const [active, setActive] = useState(false)
  const embedUrl = buildEmbedUrl(platform, sourceUrl, seekTo)
  const canEmbed = platform === 'youtube' && !!embedUrl

  const handleOpen = () => {
    if (canEmbed) {
      setActive(true)
    } else {
      Linking.openURL(sourceUrl)
    }
  }

  const pc = PLATFORM_COLORS[platform] ?? '#64748b'
  const pl = PLATFORM_LABELS[platform] ?? 'Video'

  if (canEmbed && active) {
    return (
      <View style={styles.playerWrapper}>
        <WebView
          source={{ uri: embedUrl! }}
          style={styles.player}
          allowsInlineMediaPlayback
          mediaPlaybackRequiresUserAction={false}
          javaScriptEnabled
        />
        <Pressable style={styles.closeBtn} onPress={() => setActive(false)}>
          <Ionicons name="close" size={16} color="#fff" />
        </Pressable>
      </View>
    )
  }

  return (
    <Pressable style={styles.thumbnail} onPress={handleOpen}>
      {thumbnailUrl ? (
        <Image source={{ uri: thumbnailUrl }} style={styles.thumbImage} resizeMode="cover" />
      ) : (
        <View style={[styles.thumbPlaceholder, { backgroundColor: `${pc}22` }]}>
          <Text style={[styles.thumbInitial, { color: pc }]}>{pl[0]}</Text>
        </View>
      )}

      {/* Play overlay */}
      <View style={styles.overlay}>
        <View style={styles.playBtn}>
          <Ionicons name={canEmbed ? 'play' : 'open-outline'} size={22} color="#fff" />
        </View>
        <Text style={styles.playLabel} numberOfLines={1}>
          {canEmbed ? 'Play inline' : `Open on ${pl}`}
        </Text>
      </View>

      {/* Platform badge */}
      <View style={[styles.platBadge, { backgroundColor: pc }]}>
        <Text style={styles.platText}>{pl}</Text>
      </View>
    </Pressable>
  )
}

const styles = StyleSheet.create({
  playerWrapper: {
    width: '100%',
    aspectRatio: 16 / 9,
    borderRadius: 16,
    overflow: 'hidden',
    backgroundColor: '#000',
    position: 'relative',
  },
  player: { flex: 1 },
  closeBtn: {
    position: 'absolute',
    top: 8,
    right: 8,
    width: 28,
    height: 28,
    borderRadius: 14,
    backgroundColor: 'rgba(0,0,0,0.6)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  thumbnail: {
    width: '100%',
    aspectRatio: 16 / 9,
    borderRadius: 16,
    overflow: 'hidden',
    position: 'relative',
    backgroundColor: '#0f172a',
  },
  thumbImage: { width: '100%', height: '100%' },
  thumbPlaceholder: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  thumbInitial: { fontSize: 36, fontFamily: 'Syne-ExtraBold' },
  overlay: {
    ...StyleSheet.absoluteFillObject,
    backgroundColor: 'rgba(0,0,0,0.38)',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 10,
  },
  playBtn: {
    width: 52,
    height: 52,
    borderRadius: 26,
    backgroundColor: 'rgba(255,255,255,0.25)',
    borderWidth: 2,
    borderColor: '#fff',
    alignItems: 'center',
    justifyContent: 'center',
  },
  playLabel: {
    fontFamily: 'DM-Sans-Medium',
    fontSize: 13,
    color: '#fff',
  },
  platBadge: {
    position: 'absolute',
    top: 8,
    left: 8,
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 100,
  },
  platText: { fontFamily: 'DM-Sans-Medium', fontSize: 10, color: '#fff' },
})
