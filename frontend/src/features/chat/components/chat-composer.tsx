import { AnimatePresence, motion } from 'framer-motion'
import { WandSparkles } from 'lucide-react'
import { useEffect, useRef } from 'react'

import {
  PromptInput,
  PromptInputBody,
  PromptInputFooter,
  PromptInputSubmit,
  PromptInputTextarea,
  PromptInputTools,
} from '@/components/ai-elements/prompt-input'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent } from '@/components/ui/card'
import { Separator } from '@/components/ui/separator'

export function ChatComposer({
  onSubmit,
  status,
  disabled,
  quickActions,
  errorMessage,
  focusTick,
  inputPlaceholder,
}: {
  onSubmit: (text: string) => Promise<void>
  status: 'ready' | 'submitted' | 'streaming' | 'error'
  disabled: boolean
  quickActions: string[]
  errorMessage: string | null
  focusTick: number
  inputPlaceholder: string
}) {
  const promptContainerRef = useRef<HTMLDivElement>(null)
  const submitStatus =
    status === 'streaming' || status === 'submitted' ? 'submitted' : 'ready'

  useEffect(() => {
    if (disabled) {
      return
    }
    const textarea = promptContainerRef.current?.querySelector(
      'textarea[name="message"]',
    ) as HTMLTextAreaElement | null
    textarea?.focus()
  }, [disabled, focusTick])

  return (
    <Card className="rounded-3xl border-white/80 bg-white/88 py-4 shadow-xl shadow-primary/10 ring-1 ring-border/60">
      <CardContent className="space-y-3 px-4 md:px-5" ref={promptContainerRef}>
        <PromptInput
          className="w-full"
          onSubmit={async ({ text }) => {
            await onSubmit(text)
          }}
        >
          <PromptInputBody>
            <PromptInputTextarea
              className="min-h-[88px] rounded-2xl border-none bg-transparent text-base"
              disabled={disabled}
              placeholder={inputPlaceholder}
            />
          </PromptInputBody>
          <Separator className="my-2" />
          <PromptInputFooter>
            <PromptInputTools>
              {quickActions.map((action) => (
                <Badge
                  className="rounded-full px-3 py-1.5"
                  key={action}
                  variant="secondary"
                >
                  {action}
                </Badge>
              ))}
            </PromptInputTools>
            <PromptInputSubmit
              className="rounded-full"
              disabled={disabled}
              status={submitStatus}
              variant="default"
            />
          </PromptInputFooter>
        </PromptInput>

        <AnimatePresence>
          {errorMessage ? (
            <motion.p
              animate={{ opacity: 1, y: 0 }}
              className="flex items-center gap-2 text-destructive text-xs"
              exit={{ opacity: 0, y: -6 }}
              initial={{ opacity: 0, y: 6 }}
            >
              <WandSparkles className="size-3.5" />
              {errorMessage}
            </motion.p>
          ) : null}
        </AnimatePresence>
      </CardContent>
    </Card>
  )
}
