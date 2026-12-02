import { motion } from 'framer-motion'
import { Plus } from 'lucide-react'

import type { Thread } from '@/features/chat/types'
import { Button } from '@/components/ui/button'
import { CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { cn } from '@/lib/utils'

function formatThreadTimestamp(iso: string) {
  try {
    return new Date(iso).toLocaleString(undefined, {
      dateStyle: 'medium',
      timeStyle: 'short',
    })
  } catch {
    return ''
  }
}

export function ThreadSidebar({
  threads,
  selectedThreadId,
  displayName,
  isLoading,
  errorText,
  disabled,
  onSelect,
  onCreate,
}: {
  threads: Thread[]
  selectedThreadId: string | null
  displayName: string
  isLoading: boolean
  errorText: string | null
  disabled: boolean
  onSelect: (threadId: string) => void
  onCreate: () => void
}) {
  return (
    <>
      <CardHeader className="pb-3">
        <div className="flex flex-col gap-2">
          <div className="flex items-center justify-between gap-2">
            <CardTitle className="text-xl">Threads</CardTitle>
            <Button
              disabled={disabled}
              onClick={onCreate}
              size="sm"
              type="button"
              variant="secondary"
            >
              <Plus className="size-4" />
              New
            </Button>
          </div>
          <p className="text-muted-foreground text-xs">{displayName}</p>
        </div>
      </CardHeader>
      <CardContent className="flex min-h-0 flex-1 flex-col gap-2 overflow-y-auto">
        {errorText ? (
          <p className="text-destructive text-sm">{errorText}</p>
        ) : null}
        {isLoading ? (
          <p className="text-muted-foreground text-sm">Loading threads…</p>
        ) : null}
        {!isLoading && threads.length === 0 && !errorText ? (
          <p className="text-muted-foreground text-sm">
            No threads yet. Create one to start chatting.
          </p>
        ) : null}
        {threads.map((item, index) => (
          <motion.button
            animate={{ opacity: 1, x: 0 }}
            className={cn(
              'w-full rounded-2xl border p-4 text-left shadow-sm transition-colors',
              item.id === selectedThreadId
                ? 'border-primary/50 bg-primary/5'
                : 'border-white/80 bg-background/85 hover:bg-background',
              disabled && 'pointer-events-none opacity-60',
            )}
            initial={{ opacity: 0, x: -12 }}
            key={item.id}
            onClick={() => onSelect(item.id)}
            transition={{ delay: index * 0.03, duration: 0.25 }}
            type="button"
          >
            <p className="truncate font-medium text-sm">
              {item.title?.trim() || 'New Chat'}
            </p>
            <p className="mt-1 text-muted-foreground text-xs">
              {formatThreadTimestamp(item.updated_at)}
            </p>
          </motion.button>
        ))}
      </CardContent>
    </>
  )
}
