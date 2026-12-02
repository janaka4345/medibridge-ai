import type { UIMessage } from 'ai'
import { isToolUIPart } from 'ai'
import { motion } from 'framer-motion'

import {
  Conversation,
  ConversationContent,
} from '@/components/ai-elements/conversation'
import {
  Message,
  MessageContent,
  MessageResponse,
} from '@/components/ai-elements/message'
import {
  Tool,
  ToolContent,
  ToolHeader,
  ToolInput,
  ToolOutput,
} from '@/components/ai-elements/tool'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'

export function MessageList({
  messages,
  welcomeText,
  isGenerating,
  reducedMotion,
}: {
  messages: UIMessage[]
  welcomeText: string
  isGenerating: boolean
  reducedMotion: boolean | null
}) {
  return (
    <Conversation className="h-full px-5 pt-5">
      <ConversationContent className="mx-auto w-full max-w-3xl gap-5 pb-8">
        <motion.div
          animate={{ opacity: 1, y: 0 }}
          className="mx-auto flex w-full max-w-3xl items-start gap-4"
          initial={{ opacity: 0, y: 12 }}
          transition={{
            delay: reducedMotion ? 0 : 0.12,
            duration: 0.35,
          }}
        >
          <Avatar className="mt-1 size-10">
            <AvatarImage
              alt="Assistant"
              src="https://i.pravatar.cc/100?img=47"
            />
            <AvatarFallback>AI</AvatarFallback>
          </Avatar>
          <div className="space-y-2">
            <p className="font-medium text-2xl tracking-tight">
              How can I help you?
            </p>
            <p className="max-w-2xl text-muted-foreground text-sm">
              {welcomeText}
            </p>
          </div>
        </motion.div>

        {messages.map((message, index) => (
          <motion.div
            animate={{ opacity: 1, y: 0 }}
            initial={{ opacity: 0, y: 14 }}
            key={message.id}
            transition={{
              delay: reducedMotion ? 0 : index * 0.03,
              duration: reducedMotion ? 0 : 0.25,
            }}
          >
            <Message from={message.role}>
              <MessageContent
                className={
                  message.role === 'assistant'
                    ? 'rounded-2xl bg-white/60 px-4 py-3 ring-1 ring-border/60'
                    : ''
                }
              >
                {message.parts.map((part, partIndex) => {
                  if (part.type === 'text') {
                    return (
                      <MessageResponse key={`${message.id}-${partIndex}`}>
                        {part.text}
                      </MessageResponse>
                    )
                  }
                  if (isToolUIPart(part)) {
                    return (
                      <Tool
                        key={part.toolCallId}
                        defaultOpen={
                          part.state === 'output-available' ||
                          part.state === 'output-error'
                        }
                      >
                        <ToolHeader
                          state={part.state}
                          {...(part.type === 'dynamic-tool'
                            ? {
                                type: 'dynamic-tool' as const,
                                toolName: part.toolName,
                              }
                            : { type: part.type })}
                        />
                        <ToolContent>
                          <ToolInput input={part.input} />
                          <ToolOutput
                            output={part.output}
                            errorText={part.errorText}
                          />
                        </ToolContent>
                      </Tool>
                    )
                  }
                  return null
                })}
              </MessageContent>
            </Message>
          </motion.div>
        ))}

        {isGenerating ? (
          <motion.div
            animate={{ opacity: 1, y: 0 }}
            className="mx-auto w-full max-w-3xl"
            initial={{ opacity: 0, y: -6 }}
          >
            <Message from="assistant">
              <MessageContent className="rounded-2xl bg-white/55 px-4 py-3 ring-1 ring-border/60">
                <motion.div
                  animate={{ opacity: [0.55, 1, 0.55] }}
                  className="text-muted-foreground text-sm"
                  transition={{
                    duration: 1.4,
                    ease: 'easeInOut',
                    repeat: Number.POSITIVE_INFINITY,
                  }}
                >
                  Thinking through your request...
                </motion.div>
              </MessageContent>
            </Message>
          </motion.div>
        ) : null}
      </ConversationContent>
    </Conversation>
  )
}
