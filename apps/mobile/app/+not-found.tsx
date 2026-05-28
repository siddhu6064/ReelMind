import { View, Text, StyleSheet, Pressable } from 'react-native'
import { Link, Stack } from 'expo-router'
import { SafeAreaView } from 'react-native-safe-area-context'

export default function NotFoundScreen() {
  return (
    <SafeAreaView style={styles.safe}>
      <Stack.Screen options={{ title: 'Not Found' }} />
      <View style={styles.container}>
        <Text style={styles.emoji}>🔍</Text>
        <Text style={styles.title}>Screen not found</Text>
        <Text style={styles.sub}>This route doesn't exist in ReelMind.</Text>
        <Link href="/" asChild>
          <Pressable style={styles.btn}>
            <Text style={styles.btnText}>Go to Import</Text>
          </Pressable>
        </Link>
      </View>
    </SafeAreaView>
  )
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: '#f8fafc' },
  container: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24 },
  emoji: { fontSize: 48, marginBottom: 16 },
  title: { fontFamily: 'Syne-ExtraBold', fontSize: 24, color: '#0f172a', marginBottom: 8 },
  sub: { fontFamily: 'DM-Sans', fontSize: 14, color: '#64748b', marginBottom: 24 },
  btn: {
    backgroundColor: '#4538d1', paddingHorizontal: 24, paddingVertical: 13,
    borderRadius: 14,
  },
  btnText: { fontFamily: 'DM-Sans-Medium', fontSize: 15, color: '#fff' },
})
