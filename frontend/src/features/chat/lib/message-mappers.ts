import type { UIMessage } from 'ai'

import type { StoredMessage } from '@/features/chat/types'

export function storedMessagesToUIMessages(
  messages: StoredMessage[],
): UIMessage[] {
  return messages.map((message) => ({
    id: message.id,
    role: message.role,
    parts: [{ type: 'text', text: message.content }],
  }))
}
