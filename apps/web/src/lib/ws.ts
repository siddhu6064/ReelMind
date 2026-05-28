import type { WSEvent } from '@reelmind/shared'

const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000'
const RECONNECT_DELAY = 3000
const PING_INTERVAL = 25000

type EventHandler = (event: WSEvent) => void

class ReelMindWSClient {
  private ws: WebSocket | null = null
  private ownerId: string | null = null
  private getToken: (() => Promise<string | null>) | null = null
  private handlers = new Set<EventHandler>()
  private pingTimer: ReturnType<typeof setInterval> | null = null
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null
  private shouldReconnect = false

  connect(ownerId: string, getToken: () => Promise<string | null>) {
    this.ownerId = ownerId
    this.getToken = getToken
    this.shouldReconnect = true
    this._open()
  }

  disconnect() {
    this.shouldReconnect = false
    this._clearTimers()
    this.ws?.close()
    this.ws = null
  }

  on(handler: EventHandler) {
    this.handlers.add(handler)
    return () => this.handlers.delete(handler)
  }

  private async _open() {
    if (!this.ownerId || !this.getToken) return

    try {
      const token = await this.getToken()
      if (!token) return

      this.ws = new WebSocket(`${WS_URL}/api/v1/ws/${this.ownerId}`)

      this.ws.onopen = async () => {
        // Send auth token as first message
        this.ws?.send(`Bearer ${token}`)
        this._startPing()
      }

      this.ws.onmessage = (e) => {
        try {
          const event: WSEvent = JSON.parse(e.data)
          this.handlers.forEach((h) => h(event))
        } catch {}
      }

      this.ws.onclose = () => {
        this._clearTimers()
        if (this.shouldReconnect) {
          this.reconnectTimer = setTimeout(() => this._open(), RECONNECT_DELAY)
        }
      }

      this.ws.onerror = () => {
        this.ws?.close()
      }
    } catch {
      if (this.shouldReconnect) {
        this.reconnectTimer = setTimeout(() => this._open(), RECONNECT_DELAY)
      }
    }
  }

  private _startPing() {
    this.pingTimer = setInterval(() => {
      if (this.ws?.readyState === WebSocket.OPEN) {
        this.ws.send('ping')
      }
    }, PING_INTERVAL)
  }

  private _clearTimers() {
    if (this.pingTimer) clearInterval(this.pingTimer)
    if (this.reconnectTimer) clearTimeout(this.reconnectTimer)
    this.pingTimer = null
    this.reconnectTimer = null
  }

  get isConnected() {
    return this.ws?.readyState === WebSocket.OPEN
  }
}

export const wsClient = new ReelMindWSClient()
