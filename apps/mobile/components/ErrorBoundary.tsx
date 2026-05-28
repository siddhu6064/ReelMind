import { Component, type ReactNode } from 'react'
import { View, Text, Pressable, StyleSheet } from 'react-native'
import * as Sentry from '@sentry/react-native'

interface Props { children: ReactNode; name?: string }
interface State { hasError: boolean; error: Error | null }

export default class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props)
    this.state = { hasError: false, error: null }
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error }
  }

  componentDidCatch(error: Error) {
    try { Sentry.captureException(error, { extra: { boundary: this.props.name } }) } catch {}
  }

  render() {
    if (!this.state.hasError) return this.props.children
    return (
      <View style={styles.container}>
        <Text style={styles.emoji}>⚠️</Text>
        <Text style={styles.title}>Something went wrong</Text>
        <Text style={styles.sub}>This section crashed. The rest of the app still works.</Text>
        <Pressable
          style={styles.btn}
          onPress={() => this.setState({ hasError: false, error: null })}
        >
          <Text style={styles.btnText}>Try again</Text>
        </Pressable>
      </View>
    )
  }
}

const styles = StyleSheet.create({
  container: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 32 },
  emoji: { fontSize: 32, marginBottom: 12 },
  title: { fontFamily: 'Syne-Bold', fontSize: 17, color: '#0f172a', marginBottom: 6 },
  sub: { fontFamily: 'DM-Sans', fontSize: 13, color: '#64748b', textAlign: 'center', lineHeight: 18, marginBottom: 20 },
  btn: { backgroundColor: '#4538d1', paddingHorizontal: 20, paddingVertical: 10, borderRadius: 12 },
  btnText: { fontFamily: 'DM-Sans-Medium', fontSize: 14, color: '#fff' },
})
