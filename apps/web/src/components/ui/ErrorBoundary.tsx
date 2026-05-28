import { Component, type ReactNode, type ErrorInfo } from 'react'
import { AlertTriangle, RefreshCw } from 'lucide-react'

interface Props {
  children: ReactNode
  fallback?: ReactNode
  /** Page/component name for Sentry context */
  name?: string
}

interface State {
  hasError: boolean
  error: Error | null
}

export default class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props)
    this.state = { hasError: false, error: null }
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    // Report to Sentry (no-ops if Sentry not initialised)
    try {
      const Sentry = (window as unknown as { Sentry?: { captureException: (e: Error, ctx: object) => void } }).Sentry
      Sentry?.captureException(error, {
        extra: { componentStack: info.componentStack, boundary: this.props.name },
      })
    } catch {}

    console.error(`[ErrorBoundary:${this.props.name ?? 'unknown'}]`, error, info)
  }

  render() {
    if (!this.state.hasError) return this.props.children

    if (this.props.fallback) return this.props.fallback

    return (
      <div style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        minHeight: '300px',
        padding: '2rem',
        textAlign: 'center',
      }}>
        <AlertTriangle
          size={32}
          style={{ color: 'var(--color-text-warning)', marginBottom: '1rem' }}
        />
        <h2 style={{ fontSize: '18px', fontWeight: 500, marginBottom: '8px' }}>
          Something went wrong
        </h2>
        <p style={{ fontSize: '14px', color: 'var(--color-text-secondary)', marginBottom: '1.5rem', maxWidth: '380px' }}>
          This section crashed unexpectedly. The rest of the app is still working.
        </p>
        {import.meta.env.DEV && this.state.error && (
          <pre style={{
            fontSize: '11px',
            background: 'var(--color-background-secondary)',
            padding: '12px',
            borderRadius: '8px',
            maxWidth: '500px',
            overflow: 'auto',
            textAlign: 'left',
            marginBottom: '1.5rem',
            color: 'var(--color-text-danger)',
          }}>
            {this.state.error.message}
          </pre>
        )}
        <button
          onClick={() => this.setState({ hasError: false, error: null })}
          style={{ display: 'flex', alignItems: 'center', gap: '6px', cursor: 'pointer' }}
        >
          <RefreshCw size={14} /> Try again
        </button>
      </div>
    )
  }
}
