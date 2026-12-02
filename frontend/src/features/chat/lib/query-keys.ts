export function chatThreadsKey(userId: string) {
  return ['chat-threads', userId] as const
}

export function chatMessagesKey(userId: string, threadId: string | null) {
  return ['chat-messages', userId, threadId] as const
}

export function chatSessionKey(userId: string, threadId: string | null) {
  return `${userId}:${threadId ?? 'no-thread'}`
}
