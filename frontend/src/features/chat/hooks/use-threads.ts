import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import {
  createThread,
  listMessages,
  listThreads,
} from '@/features/chat/api/thread-api'
import {
  chatMessagesKey,
  chatThreadsKey,
} from '@/features/chat/lib/query-keys'

export function useThreads(userId: string) {
  return useQuery({
    queryKey: chatThreadsKey(userId),
    queryFn: () => listThreads(userId),
  })
}

export function useThreadMessages(userId: string, threadId: string | null) {
  return useQuery({
    queryKey: chatMessagesKey(userId, threadId),
    queryFn: () => listMessages(userId, threadId!),
    enabled: Boolean(threadId),
  })
}

export function useCreateThread(userId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: () => createThread(userId),
    onSuccess: (thread) => {
      queryClient.setQueryData(chatMessagesKey(userId, thread.id), [])
      void queryClient.invalidateQueries({
        queryKey: chatThreadsKey(userId),
      })
    },
  })
}
