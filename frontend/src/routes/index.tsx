import { Link, createFileRoute } from '@tanstack/react-router'

import { buttonVariants } from '@/components/ui/button'

export const Route = createFileRoute('/')({ component: Home })

function Home() {
  return (
    <main className="flex flex-1 flex-col items-center justify-center gap-6 p-8">
      <div className="max-w-lg space-y-3 text-center">
        <h1 className="font-semibold text-3xl tracking-tight">
          Deep Agent
        </h1>
        <p className="text-muted-foreground text-sm">
          FastAPI + deepagents backend with chat streaming and deep research
          projects.
        </p>
      </div>
      <div className="flex flex-wrap items-center justify-center gap-3">
        <Link className={buttonVariants({ size: 'lg' })} to="/chat">
          Open chat
        </Link>
        <Link
          className={buttonVariants({ size: 'lg', variant: 'secondary' })}
          to="/research"
        >
          Research projects
        </Link>
      </div>
    </main>
  )
}
