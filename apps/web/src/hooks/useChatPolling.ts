/** Fire-and-poll hook for chat responses (2s interval). */

import { useState, useCallback, useRef } from 'react'
import { getSession } from '@/utils/api'
import type { ChatMessage } from '@/types'

const POLL_INTERVAL = 2000
const MAX_POLLS = 90

interface UseChatPollingResult {
  pollForResponse: (userId: string, sessionId: string, lastMessageId: string) => Promise<ChatMessage | null>
  isPolling: boolean
  timedOut: boolean
  cancelPolling: () => void
}

export function useChatPolling(): UseChatPollingResult {
  const [isPolling, setIsPolling] = useState(false)
  const [timedOut, setTimedOut] = useState(false)
  const cancelRef = useRef(false)

  const cancelPolling = useCallback(() => {
    cancelRef.current = true
  }, [])

  const pollForResponse = useCallback(async (
    userId: string,
    sessionId: string,
    lastMessageId: string,
  ): Promise<ChatMessage | null> => {
    cancelRef.current = false
    setIsPolling(true)
    setTimedOut(false)

    try {
      for (let i = 0; i < MAX_POLLS; i++) {
        if (cancelRef.current) return null

        const { messages } = await getSession(userId, sessionId)

        // Look for a new assistant message after the user's message
        const newMessage = messages.find(
          m => m.role === 'assistant' && m.messageId > lastMessageId,
        )

        if (newMessage) return newMessage

        await new Promise(resolve => setTimeout(resolve, POLL_INTERVAL))
      }

      setTimedOut(true)
      return null
    } finally {
      setIsPolling(false)
    }
  }, [])

  return { pollForResponse, isPolling, timedOut, cancelPolling }
}
