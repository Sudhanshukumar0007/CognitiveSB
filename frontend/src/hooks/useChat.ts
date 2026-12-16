import { useState, useCallback, useEffect, useRef } from 'react'
import { toast } from 'sonner'
import { getMessages, streamChat } from '../lib/api'
import type { ChatMode, Citation } from '../lib/api'
import { v4 as uuidv4 } from 'uuid'

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  streaming?: boolean
  error?: boolean
  citations?: Citation[]
}

export function useChat(sessionId: string) {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [historyLoading, setHistoryLoading] = useState(true)
  const [currentMode, setCurrentMode] = useState<ChatMode>('simple')
  const abortRef = useRef<(() => void) | null>(null)

  // FE-01: restore the conversation stored on the server. The chat component is
  // keyed by sessionId, so state starts fresh for every session.
  useEffect(() => {
    let cancelled = false
    getMessages(sessionId)
      .then(({ messages: stored }) => {
        if (cancelled) return
        setMessages(stored.map(m => ({ id: `db-${m.id}`, role: m.role, content: m.content })))
      })
      .catch(() => {
        if (!cancelled) toast.error('Could not load previous messages')
      })
      .finally(() => {
        if (!cancelled) setHistoryLoading(false)
      })
    return () => {
      cancelled = true
      abortRef.current?.() // stop any in-flight stream when leaving the session
      abortRef.current = null
    }
  }, [sessionId])

  const sendMessage = useCallback((text: string, mode: ChatMode) => {
    if (!text.trim()) return

    const astMsgId = uuidv4()
    setMessages(prev => [
      ...prev,
      { id: uuidv4(), role: 'user', content: text },
      { id: astMsgId, role: 'assistant', content: '', streaming: true },
    ])
    setIsLoading(true)

    const update = (patch: (msg: ChatMessage) => ChatMessage) =>
      setMessages(prev => prev.map(msg => (msg.id === astMsgId ? patch(msg) : msg)))

    abortRef.current = streamChat(text, sessionId, mode, {
      onToken: token => update(msg => ({ ...msg, content: msg.content + token })),
      onDone: () => {
        update(msg => ({ ...msg, streaming: false }))
        setIsLoading(false)
      },
      onError: err => {
        toast.error(err)
        update(msg => ({ ...msg, error: true, streaming: false }))
        setIsLoading(false)
      },
      onCitations: citations => update(msg => ({ ...msg, citations })),
    })
  }, [sessionId])

  return {
    messages,
    isLoading,
    historyLoading,
    currentMode,
    setCurrentMode,
    sendMessage,
    setMessages,
  }
}
