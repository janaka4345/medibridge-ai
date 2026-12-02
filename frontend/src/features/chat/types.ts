export type Thread = {
  id: string
  title: string | null
  created_at: string
  updated_at: string
}

export type StoredMessage = {
  id: string
  role: 'user' | 'assistant'
  content: string
  created_at: string
}
