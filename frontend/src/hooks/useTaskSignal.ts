import { useEffect, useRef } from 'react'

// Keep the worker running, but stop waiting for its result when the panel closes.
export function useTaskSignal() {
  const current = useRef<AbortController | null>(null)
  useEffect(() => () => current.current?.abort(), [])
  return () => {
    current.current?.abort()
    current.current = new AbortController()
    return current.current.signal
  }
}
