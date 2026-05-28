/**
 * useAutoSave — debounced auto-save for note fields.
 * Fires saveFn after `delay` ms of no changes.
 * Returns { saving, saved, error } for UI feedback.
 */
import { useCallback, useEffect, useRef, useState } from 'react'

type Status = 'idle' | 'saving' | 'saved' | 'error'

interface Options<T> {
  value: T
  saveFn: (value: T) => Promise<void>
  delay?: number
  enabled?: boolean
}

export function useAutoSave<T>({ value, saveFn, delay = 1000, enabled = true }: Options<T>) {
  const [status, setStatus] = useState<Status>('idle')
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const latestValue = useRef<T>(value)
  const latestSaveFn = useRef(saveFn)
  const isMounted = useRef(true)

  useEffect(() => { latestSaveFn.current = saveFn }, [saveFn])
  useEffect(() => { return () => { isMounted.current = false } }, [])

  const save = useCallback(async (val: T) => {
    setStatus('saving')
    try {
      await latestSaveFn.current(val)
      if (isMounted.current) setStatus('saved')
      // Reset to idle after 2s
      setTimeout(() => { if (isMounted.current) setStatus('idle') }, 2000)
    } catch {
      if (isMounted.current) setStatus('error')
    }
  }, [])

  useEffect(() => {
    if (!enabled) return
    // Don't auto-save on first render — only on changes
    if (value === latestValue.current) return
    latestValue.current = value

    if (timerRef.current) clearTimeout(timerRef.current)
    setStatus('idle')
    timerRef.current = setTimeout(() => save(value), delay)

    return () => { if (timerRef.current) clearTimeout(timerRef.current) }
  }, [value, delay, enabled, save])

  return {
    saving: status === 'saving',
    saved: status === 'saved',
    error: status === 'error',
    status,
  }
}
