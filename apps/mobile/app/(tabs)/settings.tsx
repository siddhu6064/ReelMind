import { View, Text, Pressable, StyleSheet, ScrollView, Alert, Linking } from 'react-native'
import { SafeAreaView } from 'react-native-safe-area-context'
import { useUser, useAuth } from '@clerk/clerk-expo'
import { useQuery } from '@tanstack/react-query'
import { Ionicons } from '@expo/vector-icons'
import { usersApi } from '@/lib/api'

const FREE_LIMIT = 10

export default function SettingsTab() {
  const { user } = useUser()
  const { signOut } = useAuth()

  const { data: me } = useQuery({
    queryKey: ['me'],
    queryFn: usersApi.me,
  })

  const isPro = me?.tier === 'pro'
  const used = me?.notes_this_month ?? 0
  const pct = Math.min(100, (used / FREE_LIMIT) * 100)

  const handleSignOut = () => {
    Alert.alert('Sign out', 'Are you sure you want to sign out?', [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Sign out', style: 'destructive', onPress: () => signOut() },
    ])
  }

  const handleUpgrade = () => {
    Linking.openURL('https://app.reelmind.app/settings#billing')
  }

  return (
    <SafeAreaView style={styles.safe} edges={['top']}>
      <ScrollView style={styles.scroll} contentContainerStyle={styles.content}>
        <Text style={styles.pageTitle}>Settings</Text>

        {/* Account */}
        <View style={styles.section}>
          <Text style={styles.sectionLabel}>Account</Text>
          <View style={styles.card}>
            <View style={styles.accountRow}>
              <View style={styles.avatar}>
                <Text style={styles.avatarText}>
                  {(user?.firstName?.[0] ?? '') + (user?.lastName?.[0] ?? '')}
                </Text>
              </View>
              <View style={styles.accountInfo}>
                <Text style={styles.accountName}>
                  {user?.firstName} {user?.lastName}
                </Text>
                <Text style={styles.accountEmail}>
                  {user?.primaryEmailAddress?.emailAddress}
                </Text>
              </View>
              {isPro && (
                <View style={styles.proBadge}>
                  <Text style={styles.proBadgeText}>PRO</Text>
                </View>
              )}
            </View>
          </View>
        </View>

        {/* Usage */}
        <View style={styles.section}>
          <Text style={styles.sectionLabel}>Usage</Text>
          <View style={styles.card}>
            {isPro ? (
              <View style={styles.proUsage}>
                <Ionicons name="flash" size={20} color="#4538d1" />
                <Text style={styles.proUsageText}>Unlimited notes on Pro</Text>
              </View>
            ) : (
              <>
                <View style={styles.usageHeader}>
                  <Text style={styles.usageLabel}>Notes this month</Text>
                  <Text style={[styles.usageCount, used >= FREE_LIMIT && styles.usageAtLimit]}>
                    {used} / {FREE_LIMIT}
                  </Text>
                </View>
                <View style={styles.progressTrack}>
                  <View
                    style={[
                      styles.progressFill,
                      { width: `${pct}%` as any },
                      pct >= 100 && styles.progressAtLimit,
                      pct >= 80 && pct < 100 && styles.progressWarning,
                    ]}
                  />
                </View>
                <Text style={styles.usageNote}>Resets on the 1st of each month</Text>

                {used >= 8 && (
                  <Pressable style={styles.upgradeRow} onPress={handleUpgrade}>
                    <Ionicons name="flash" size={16} color="#4538d1" />
                    <Text style={styles.upgradeRowText}>Upgrade to Pro for unlimited notes</Text>
                    <Ionicons name="arrow-forward" size={14} color="#4538d1" />
                  </Pressable>
                )}
              </>
            )}
          </View>
        </View>

        {/* Billing */}
        {!isPro && (
          <View style={styles.section}>
            <Text style={styles.sectionLabel}>Upgrade</Text>
            <Pressable style={styles.upgradeCard} onPress={handleUpgrade}>
              <View style={styles.upgradeCardContent}>
                <Text style={styles.upgradeCardTitle}>ReelMind Pro</Text>
                <Text style={styles.upgradeCardPrice}>$9.99 / month</Text>
                <View style={styles.upgradeFeatures}>
                  {['Unlimited notes & collections', 'Library-wide AI chat', 'Notion export', 'Priority processing'].map((f) => (
                    <View key={f} style={styles.upgradeFeatureRow}>
                      <Text style={styles.upgradeFeatureCheck}>✓</Text>
                      <Text style={styles.upgradeFeatureText}>{f}</Text>
                    </View>
                  ))}
                </View>
              </View>
              <View style={styles.upgradeButton}>
                <Text style={styles.upgradeButtonText}>Upgrade →</Text>
              </View>
            </Pressable>
          </View>
        )}

        {/* Links */}
        <View style={styles.section}>
          <Text style={styles.sectionLabel}>More</Text>
          <View style={styles.card}>
            {[
              { label: 'Privacy Policy', url: 'https://reelmind.app/privacy', icon: 'shield-outline' },
              { label: 'Terms of Service', url: 'https://reelmind.app/terms', icon: 'document-text-outline' },
              { label: 'Open web app', url: 'https://app.reelmind.app', icon: 'globe-outline' },
            ].map((item, i, arr) => (
              <Pressable
                key={item.label}
                style={[styles.linkRow, i < arr.length - 1 && styles.linkRowBorder]}
                onPress={() => Linking.openURL(item.url)}
              >
                <Ionicons name={item.icon as any} size={18} color="#64748b" />
                <Text style={styles.linkLabel}>{item.label}</Text>
                <Ionicons name="chevron-forward" size={14} color="#cbd5e1" />
              </Pressable>
            ))}
          </View>
        </View>

        {/* Sign out */}
        <Pressable style={styles.signOutBtn} onPress={handleSignOut}>
          <Ionicons name="log-out-outline" size={18} color="#ef4444" />
          <Text style={styles.signOutText}>Sign out</Text>
        </Pressable>

        <Text style={styles.version}>ReelMind v1.0.0</Text>
      </ScrollView>
    </SafeAreaView>
  )
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: '#f8fafc' },
  scroll: { flex: 1 },
  content: { padding: 20, paddingBottom: 40 },
  pageTitle: { fontFamily: 'Syne-ExtraBold', fontSize: 26, color: '#0f172a', marginBottom: 24 },
  section: { marginBottom: 20 },
  sectionLabel: { fontFamily: 'DM-Sans-Medium', fontSize: 11, color: '#94a3b8', textTransform: 'uppercase', letterSpacing: 0.8, marginBottom: 8, marginLeft: 4 },
  card: { backgroundColor: '#fff', borderRadius: 18, borderWidth: 1, borderColor: '#f1f5f9', overflow: 'hidden' },
  accountRow: { flexDirection: 'row', alignItems: 'center', gap: 12, padding: 16 },
  avatar: { width: 44, height: 44, borderRadius: 22, backgroundColor: '#eef2ff', alignItems: 'center', justifyContent: 'center' },
  avatarText: { fontFamily: 'Syne-Bold', fontSize: 16, color: '#4538d1' },
  accountInfo: { flex: 1 },
  accountName: { fontFamily: 'DM-Sans-Medium', fontSize: 15, color: '#0f172a' },
  accountEmail: { fontFamily: 'DM-Sans', fontSize: 12, color: '#94a3b8', marginTop: 2 },
  proBadge: { backgroundColor: '#eef2ff', paddingHorizontal: 10, paddingVertical: 4, borderRadius: 100 },
  proBadgeText: { fontFamily: 'Syne-Bold', fontSize: 11, color: '#4538d1' },
  proUsage: { flexDirection: 'row', alignItems: 'center', gap: 10, padding: 16 },
  proUsageText: { fontFamily: 'DM-Sans-Medium', fontSize: 14, color: '#334155' },
  usageHeader: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', padding: 16, paddingBottom: 10 },
  usageLabel: { fontFamily: 'DM-Sans', fontSize: 14, color: '#334155' },
  usageCount: { fontFamily: 'Syne-Bold', fontSize: 15, color: '#0f172a' },
  usageAtLimit: { color: '#ef4444' },
  progressTrack: { height: 6, backgroundColor: '#f1f5f9', marginHorizontal: 16, borderRadius: 3, overflow: 'hidden' },
  progressFill: { height: '100%', backgroundColor: '#4538d1', borderRadius: 3 },
  progressAtLimit: { backgroundColor: '#ef4444' },
  progressWarning: { backgroundColor: '#f59e0b' },
  usageNote: { fontFamily: 'DM-Sans', fontSize: 12, color: '#94a3b8', padding: 16, paddingTop: 8 },
  upgradeRow: { flexDirection: 'row', alignItems: 'center', gap: 8, backgroundColor: '#eef2ff', marginHorizontal: 12, marginBottom: 12, paddingHorizontal: 12, paddingVertical: 10, borderRadius: 12 },
  upgradeRowText: { flex: 1, fontFamily: 'DM-Sans-Medium', fontSize: 13, color: '#4538d1' },
  upgradeCard: { backgroundColor: '#4538d1', borderRadius: 18, overflow: 'hidden' },
  upgradeCardContent: { padding: 20 },
  upgradeCardTitle: { fontFamily: 'Syne-ExtraBold', fontSize: 20, color: '#fff', marginBottom: 2 },
  upgradeCardPrice: { fontFamily: 'DM-Sans', fontSize: 14, color: 'rgba(255,255,255,0.7)', marginBottom: 16 },
  upgradeFeatures: { gap: 8 },
  upgradeFeatureRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  upgradeFeatureCheck: { color: '#a8f7d4', fontSize: 14, fontFamily: 'DM-Sans-Medium' },
  upgradeFeatureText: { fontFamily: 'DM-Sans', fontSize: 14, color: 'rgba(255,255,255,0.85)' },
  upgradeButton: { backgroundColor: '#a8f7d4', margin: 16, marginTop: 0, borderRadius: 14, paddingVertical: 14, alignItems: 'center' },
  upgradeButtonText: { fontFamily: 'Syne-Bold', fontSize: 15, color: '#0a2e20' },
  linkRow: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingHorizontal: 16, paddingVertical: 14 },
  linkRowBorder: { borderBottomWidth: 1, borderBottomColor: '#f1f5f9' },
  linkLabel: { flex: 1, fontFamily: 'DM-Sans', fontSize: 14, color: '#334155' },
  signOutBtn: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8, paddingVertical: 14, borderRadius: 16, borderWidth: 1, borderColor: '#fee2e2', marginTop: 8 },
  signOutText: { fontFamily: 'DM-Sans-Medium', fontSize: 14, color: '#ef4444' },
  version: { fontFamily: 'DM-Sans', fontSize: 12, color: '#cbd5e1', textAlign: 'center', marginTop: 20 },
})
