import { Link } from '@tanstack/react-router'
import { LayoutGroup, motion, useReducedMotion } from 'framer-motion'
import { ArrowLeft, Plus, Sparkles } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState } from 'react'

import { AnimatedBackdrop } from '@/features/chat/components/animated-backdrop'
import { ChatComposer } from '@/features/chat/components/chat-composer'
import { MessageList } from '@/features/chat/components/message-list'
import { ThreadSidebar } from '@/features/chat/components/thread-sidebar'
import { DEV_CHAT_USER } from '@/features/chat/constants/dev-user'
import { useChatSession } from '@/features/chat/hooks/use-chat-session'
import { useCreateThread, useThreads } from '@/features/chat/hooks/use-threads'
import { Badge } from '@/components/ui/badge'
import { Button, buttonVariants } from '@/components/ui/button'
import { Card, CardContent, CardHeader } from '@/components/ui/card'
import { TooltipProvider } from '@/components/ui/tooltip'
import { cn } from '@/lib/utils'

const quickActions = ['Summarize docs', 'Design ideas', 'Product strategy']

export function ChatPage() {
  const userId = DEV_CHAT_USER.userId
  const shouldReduceMotion = useReducedMotion()
  const [selectedThreadId, setSelectedThreadId] = useState<string | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [focusTick, setFocusTick] = useState(0)

  const threadsQuery = useThreads(userId)
  const createThreadMutation = useCreateThread(userId)
  const { messages, sendMessage, status, error } = useChatSession(
    userId,
    selectedThreadId,
  )

  const welcomeText = useMemo(
    () =>
      'Hi there. I can help summarize content, brainstorm ideas, and draft polished responses.',
    [],
  )

  useEffect(() => {
    const threads = threadsQuery.data
    if (!threads?.length) {
      return
    }
    setSelectedThreadId((prev) => prev ?? threads[0]!.id)
  }, [threadsQuery.data])

  const threads = threadsQuery.data ?? []
  const activeThread = threads.find((thread) => thread.id === selectedThreadId)
  const mainTitle = activeThread?.title?.trim() || 'New Chat'
  const showConversation = Boolean(selectedThreadId)
  const isGenerating = status === 'streaming' || status === 'submitted'
  const threadsErrorText =
    threadsQuery.error instanceof Error ? threadsQuery.error.message : null

  const handleNewThread = useCallback(() => {
    createThreadMutation.mutate(undefined, {
      onSuccess: (thread) => {
        setSelectedThreadId(thread.id)
        setErrorMessage(null)
      },
    })
  }, [createThreadMutation])

  const handleSubmit = useCallback(
    async (text: string) => {
      const trimmedText = text.trim()
      if (!trimmedText || !selectedThreadId) {
        return
      }

      setErrorMessage(null)
      try {
        await sendMessage({ text: trimmedText })
      } catch {
        setErrorMessage('Could not reach the assistant. Please try again.')
      } finally {
        setFocusTick((current) => current + 1)
      }
    },
    [selectedThreadId, sendMessage],
  )

  const displayError =
    errorMessage ?? (error instanceof Error ? error.message : null)

  return (
    <TooltipProvider>
      <main className="relative h-dvh overflow-hidden bg-linear-to-b from-background via-background to-secondary/20 p-4 md:p-8">
        <AnimatedBackdrop reducedMotion={shouldReduceMotion} />

        <motion.section
          animate={{ opacity: 1, scale: 1, y: 0 }}
          className="relative mx-auto grid h-full w-full max-w-7xl grid-cols-1 gap-5 overflow-hidden lg:grid-cols-[320px_1fr]"
          initial={{ opacity: 0, scale: 0.96, y: 26 }}
          transition={{
            duration: shouldReduceMotion ? 0 : 0.5,
            ease: 'easeOut',
          }}
        >
          <Card className="hidden h-full border-white/70 bg-white/65 backdrop-blur-xl lg:flex lg:flex-col">
            <ThreadSidebar
              disabled={isGenerating || createThreadMutation.isPending}
              displayName={DEV_CHAT_USER.displayName}
              errorText={threadsErrorText}
              isLoading={threadsQuery.isLoading}
              onCreate={handleNewThread}
              onSelect={setSelectedThreadId}
              selectedThreadId={selectedThreadId}
              threads={threads}
            />
          </Card>

          <Card className="flex h-full flex-col overflow-hidden border-white/70 bg-white/65 backdrop-blur-xl">
            <CardHeader className="border-b border-border/60 pb-4">
              <div className="flex items-center justify-between gap-3">
                <div className="flex min-w-0 items-center gap-3">
                  <Link
                    className={buttonVariants({
                      size: 'icon',
                      variant: 'ghost',
                    })}
                    to="/"
                  >
                    <ArrowLeft className="size-4" />
                  </Link>
                  <div className="min-w-0">
                    <p className="truncate font-semibold text-lg tracking-tight">
                      {mainTitle}
                    </p>
                    <p className="text-muted-foreground text-xs">
                      Streaming via Vercel AI SDK protocol
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    className="lg:hidden"
                    disabled={isGenerating || createThreadMutation.isPending}
                    onClick={handleNewThread}
                    size="sm"
                    type="button"
                    variant="secondary"
                  >
                    <Plus className="size-4" />
                    New
                  </Button>
                  <Badge className="gap-1" variant="secondary">
                    <Sparkles className="size-3.5" />
                    AI Assistant
                  </Badge>
                </div>
              </div>
            </CardHeader>

            <CardContent
              className={cn(
                'flex min-h-0 flex-1 flex-col overflow-hidden px-0',
                !showConversation && 'justify-center',
              )}
            >
              <div
                className={cn(
                  'min-h-0 flex-1 overflow-hidden',
                  !showConversation && 'hidden',
                )}
              >
                <MessageList
                  isGenerating={isGenerating}
                  messages={messages}
                  reducedMotion={shouldReduceMotion}
                  welcomeText={welcomeText}
                />
              </div>

              <LayoutGroup>
                {!showConversation ? (
                  <motion.div
                    animate={{ opacity: 1, y: 0 }}
                    className="mx-auto mb-4 w-full max-w-3xl px-5 text-center"
                    initial={{ opacity: 0, y: 12 }}
                    transition={{ duration: shouldReduceMotion ? 0 : 0.25 }}
                  >
                    <p className="font-medium text-2xl tracking-tight">
                      Start with a thread
                    </p>
                    <p className="mt-2 text-muted-foreground text-sm">
                      Create a thread to load the assistant and send messages.
                    </p>
                  </motion.div>
                ) : null}

                <div
                  className={cn(
                    'z-20 px-5 py-4',
                    showConversation
                      ? 'border-t border-border/65 bg-background/75 backdrop-blur-lg'
                      : 'bg-transparent',
                  )}
                >
                  <motion.div
                    className="mx-auto w-full max-w-3xl"
                    layout
                    layoutId="chat-composer"
                    transition={
                      shouldReduceMotion
                        ? { duration: 0 }
                        : {
                            type: 'spring',
                            stiffness: 260,
                            damping: 28,
                            mass: 0.8,
                          }
                    }
                  >
                    <ChatComposer
                      disabled={
                        isGenerating ||
                        !selectedThreadId ||
                        createThreadMutation.isPending
                      }
                      errorMessage={displayError}
                      focusTick={focusTick}
                      inputPlaceholder={
                        !selectedThreadId
                          ? 'Create or select a thread…'
                          : createThreadMutation.isPending
                            ? 'Creating thread…'
                            : 'Ask anything...'
                      }
                      onSubmit={handleSubmit}
                      quickActions={quickActions}
                      status={status}
                    />
                  </motion.div>
                </div>
              </LayoutGroup>
            </CardContent>
          </Card>
        </motion.section>
      </main>
    </TooltipProvider>
  )
}
