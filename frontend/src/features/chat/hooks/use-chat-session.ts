import { useChat } from '@ai-sdk/react'
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useRef } from 'react'

import { createChatTransport } from '@/features/chat/api/chat-transport'
import { storedMessagesToUIMessages } from '@/features/chat/lib/message-mappers'
import {
  chatMessagesKey,
  chatSessionKey,
  chatThreadsKey,
} from '@/features/chat/lib/query-keys'
import { useThreadMessages } from '@/features/chat/hooks/use-threads'

export function useChatSession(userId: string, threadId: string | null) {
  const queryClient = useQueryClient()
  const messagesQuery = useThreadMessages(userId, threadId)
  const chatSessionId = chatSessionKey(userId, threadId)

  const transport = useMemo(() => {
    if (!threadId) {
      return undefined
    }
    return createChatTransport(userId, threadId)
  }, [threadId, userId])

  const chat = useChat({
    id: chatSessionId,
    transport,
    onFinish: () => {
      if (!threadId) {
        return
      }
      void queryClient.invalidateQueries({
        queryKey: chatThreadsKey(userId),
      })
      void queryClient.invalidateQueries({
        queryKey: chatMessagesKey(userId, threadId),
      })
    },
  })
  const { setMessages, status } = chat

  const hydratedSessionRef = useRef<string | null>(null)

  useEffect(() => {
    if (!threadId) {
      hydratedSessionRef.current = null
      setMessages([])
      return
    }

    if (hydratedSessionRef.current === chatSessionId) {
      return
    }

    hydratedSessionRef.current = null
    setMessages([])
  }, [chatSessionId, threadId, setMessages])

  useEffect(() => {
    if (!threadId) {
      return
    }
    if (hydratedSessionRef.current === chatSessionId) {
      return
    }
    if (messagesQuery.isFetching || status !== 'ready') {
      return
    }
    if (!messagesQuery.data) {
      return
    }

    setMessages(storedMessagesToUIMessages(messagesQuery.data))
    hydratedSessionRef.current = chatSessionId
  }, [
    chatSessionId,
    threadId,
    messagesQuery.data,
    messagesQuery.isFetching,
    status,
    setMessages,
  ])

  return {
    ...chat,
    messagesQuery,
  }
}
