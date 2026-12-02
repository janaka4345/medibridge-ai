import { motion } from 'framer-motion'

export function AnimatedBackdrop({
  reducedMotion,
}: {
  reducedMotion: boolean | null
}) {
  return (
    <div
      aria-hidden
      className="pointer-events-none absolute inset-0 overflow-hidden"
    >
      <motion.div
        animate={
          reducedMotion
            ? undefined
            : { scale: [1, 1.05, 1], x: [0, -24, 0], y: [0, 24, 0] }
        }
        className="absolute -top-24 -left-12 size-72 rounded-full bg-primary/20 blur-3xl"
        transition={{
          duration: 10,
          ease: 'easeInOut',
          repeat: Number.POSITIVE_INFINITY,
        }}
      />
      <motion.div
        animate={
          reducedMotion
            ? undefined
            : { scale: [1, 1.08, 1], x: [0, 26, 0], y: [0, -20, 0] }
        }
        className="absolute right-6 bottom-4 size-80 rounded-full bg-accent/30 blur-3xl"
        transition={{
          duration: 12,
          ease: 'easeInOut',
          repeat: Number.POSITIVE_INFINITY,
        }}
      />
    </div>
  )
}
