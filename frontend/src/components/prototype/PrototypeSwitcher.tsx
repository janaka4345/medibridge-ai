import { useEffect } from 'react'
import { Link } from '@tanstack/react-router'
import { ArrowLeft, ArrowRight, FlaskConical } from 'lucide-react'

export type VariantKey = 'A' | 'B' | 'C'

export interface VariantOption {
  key: VariantKey
  name: string
}

interface PrototypeSwitcherProps {
  surface: 'discovery' | 'admin-review'
  variants: VariantOption[]
  current: VariantKey
  onSelect: (next: VariantKey) => void
}

export function PrototypeSwitcher({
  surface,
  variants,
  current,
  onSelect,
}: PrototypeSwitcherProps) {
  const currentIndex = Math.max(
    0,
    variants.findIndex((v) => v.key === current),
  )
  const currentOption = variants[currentIndex] ?? variants[0]

  const cycle = (delta: number) => {
    const nextIndex = (currentIndex + delta + variants.length) % variants.length
    onSelect(variants[nextIndex].key)
  }

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null
      if (
        target &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.tagName === 'SELECT' ||
          target.isContentEditable)
      ) {
        return
      }
      if (event.key === 'ArrowLeft') {
        event.preventDefault()
        cycle(-1)
      } else if (event.key === 'ArrowRight') {
        event.preventDefault()
        cycle(1)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [currentIndex, variants, onSelect])

  if (import.meta.env.PROD) {
    return null
  }

  return (
    <div
      role="region"
      aria-label="Prototype variant switcher"
      className="fixed bottom-4 left-1/2 z-50 flex -translate-x-1/2 items-center gap-2 rounded-full border border-slate-700/80 bg-slate-950/95 px-2.5 py-1.5 text-xs text-slate-100 shadow-2xl backdrop-blur"
    >
      <span className="hidden items-center gap-1.5 rounded-full bg-amber-500/15 px-2 py-0.5 font-medium text-amber-300 sm:inline-flex">
        <FlaskConical className="size-3.5" />
        Prototype
      </span>

      <div className="flex items-center rounded-full bg-slate-900 p-0.5">
        <Link
          to="/prototype/discovery"
          search={{ variant: current }}
          className={`rounded-full px-2.5 py-1 transition-colors ${
            surface === 'discovery'
              ? 'bg-teal-600 font-medium text-white'
              : 'text-slate-300 hover:text-white'
          }`}
        >
          Patient Discovery
        </Link>
        <Link
          to="/prototype/admin-review"
          search={{ variant: current }}
          className={`rounded-full px-2.5 py-1 transition-colors ${
            surface === 'admin-review'
              ? 'bg-teal-600 font-medium text-white'
              : 'text-slate-300 hover:text-white'
          }`}
        >
          Admin Review
        </Link>
      </div>

      <div className="h-4 w-px bg-slate-700" />

      <div className="flex items-center gap-1.5">
        <button
          type="button"
          onClick={() => cycle(-1)}
          aria-label="Previous layout variant"
          className="inline-flex size-7 items-center justify-center rounded-full bg-slate-800 text-slate-200 transition-colors hover:bg-slate-700 hover:text-white"
        >
          <ArrowLeft className="size-3.5" />
        </button>

        <span className="min-w-44 text-center font-medium text-white">
          {currentOption.key} ({currentOption.name})
        </span>

        <button
          type="button"
          onClick={() => cycle(1)}
          aria-label="Next layout variant"
          className="inline-flex size-7 items-center justify-center rounded-full bg-slate-800 text-slate-200 transition-colors hover:bg-slate-700 hover:text-white"
        >
          <ArrowRight className="size-3.5" />
        </button>
      </div>
    </div>
  )
}
