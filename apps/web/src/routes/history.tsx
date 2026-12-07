import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, createFileRoute } from '@tanstack/react-router'
import {
  ArrowRight,
  Bookmark,
  History,
  MessageSquare,
  Trash2,
} from 'lucide-react'

import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Spinner } from '@/components/ui/spinner'
import { RoleGuard } from '@/features/auth/role-guard'
import { formatDateShort } from '@/features/directory/formatters'
import { VerificationBadge } from '@/features/directory/verification-badge'
import {
  deleteDiscoveryThread,
  fetchDiscoveryThreads,
  fetchSavedDoctors,
  removeSavedDoctorBookmark,
} from '@/features/discovery/api'
import { GuestTransferBanner } from '@/features/discovery/guest-transfer-banner'
import {
  DISCOVERY_SAVED_DOCTORS_QUERY_KEY,
  DISCOVERY_THREADS_QUERY_KEY,
} from '@/features/discovery/types'

export const Route = createFileRoute('/history')({
  component: SavedHistoryPage,
})

export function SavedHistoryPage() {
  return (
    <RoleGuard
      requireSignedIn
      requirePatientContent
      sectionTitle="Saved History"
    >
      <SavedHistoryContent />
    </RoleGuard>
  )
}

function SavedHistoryContent() {
  const queryClient = useQueryClient()

  const threadsQuery = useQuery({
    queryKey: DISCOVERY_THREADS_QUERY_KEY,
    queryFn: fetchDiscoveryThreads,
  })

  const savedDoctorsQuery = useQuery({
    queryKey: DISCOVERY_SAVED_DOCTORS_QUERY_KEY,
    queryFn: fetchSavedDoctors,
  })

  const deleteThreadMutation = useMutation({
    mutationFn: deleteDiscoveryThread,
    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: DISCOVERY_THREADS_QUERY_KEY,
      })
    },
  })

  const removeSavedDoctorMutation = useMutation({
    mutationFn: removeSavedDoctorBookmark,
    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: DISCOVERY_SAVED_DOCTORS_QUERY_KEY,
      })
    },
  })

  const threads = threadsQuery.data ?? []
  const savedDoctors = savedDoctorsQuery.data ?? []

  return (
    <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-6 px-6 py-10">
      <header className="space-y-1">
        <h1 className="text-2xl font-semibold tracking-tight">Saved History</h1>
        <p className="text-sm text-muted-foreground">
          Review or delete your saved doctor discovery conversations and
          bookmarked doctors at any time.
        </p>
      </header>

      <GuestTransferBanner />

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Saved Conversations */}
        <Card className="lg:col-span-7">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <History className="size-4" aria-hidden="true" />
              Your Saved Conversations
            </CardTitle>
            <CardDescription>
              Open any past conversation to continue where you left off.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {threadsQuery.isLoading ? (
              <div className="flex items-center gap-2 py-6 text-sm text-muted-foreground">
                <Spinner className="size-4" />
                Loading saved conversations…
              </div>
            ) : threads.length === 0 ? (
              <div className="space-y-3 py-2 text-sm text-muted-foreground">
                <p>You have no saved conversations yet.</p>
                <Button asChild size="sm" variant="outline">
                  <Link to="/discover">
                    Start a Doctor Discovery Conversation
                    <ArrowRight
                      className="ml-1.5 size-3.5"
                      aria-hidden="true"
                    />
                  </Link>
                </Button>
              </div>
            ) : (
              threads.map((thread) => (
                <div
                  key={thread.id}
                  data-testid="saved-thread-row"
                  className="flex items-center justify-between gap-3 rounded-lg border border-border bg-muted/30 p-3.5"
                >
                  <div className="min-w-0">
                    <Link
                      to="/discover"
                      search={{ threadId: thread.id }}
                      className="flex items-center gap-2 text-sm font-medium text-foreground hover:text-primary hover:underline"
                    >
                      <MessageSquare
                        className="size-4 shrink-0 text-primary"
                        aria-hidden="true"
                      />
                      <span className="truncate">
                        {thread.title || 'Doctor Discovery Conversation'}
                      </span>
                    </Link>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {thread.turnCount}{' '}
                      {thread.turnCount === 1 ? 'update' : 'updates'} · Updated{' '}
                      {formatDateShort(thread.updatedAt) ?? 'recently'}
                    </p>
                  </div>

                  <Button
                    type="button"
                    variant="ghost"
                    size="icon-xs"
                    disabled={deleteThreadMutation.isPending}
                    aria-label="Delete conversation"
                    onClick={() => deleteThreadMutation.mutate(thread.id)}
                  >
                    <Trash2
                      className="size-4 text-muted-foreground hover:text-destructive"
                      aria-hidden="true"
                    />
                  </Button>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        {/* Saved Doctors */}
        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <Bookmark className="size-4" aria-hidden="true" />
              Saved Doctors
            </CardTitle>
            <CardDescription>
              Doctors you bookmarked from discovery or the directory.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {savedDoctorsQuery.isLoading ? (
              <div className="flex items-center gap-2 py-6 text-sm text-muted-foreground">
                <Spinner className="size-4" />
                Loading saved doctors…
              </div>
            ) : savedDoctors.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No doctors saved yet. Bookmark doctors from your discovery
                shortlist to find them quickly here.
              </p>
            ) : (
              savedDoctors.map((item) => (
                <div
                  key={item.id}
                  data-testid="saved-doctor-row"
                  className="flex items-start justify-between gap-3 rounded-lg border border-border bg-muted/30 p-3.5"
                >
                  <div className="min-w-0 space-y-1">
                    <p className="text-sm font-medium text-foreground">
                      {item.doctor?.canonicalName ?? 'Doctor profile'}
                    </p>
                    {item.doctor?.title ? (
                      <p className="text-xs text-muted-foreground">
                        {item.doctor.title}
                      </p>
                    ) : null}
                    {item.doctor ? (
                      <VerificationBadge
                        status={item.doctor.verificationStatus}
                        label={item.doctor.verificationBadgeLabel}
                      />
                    ) : null}
                  </div>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon-xs"
                    disabled={removeSavedDoctorMutation.isPending}
                    aria-label={`Remove ${item.doctor?.canonicalName ?? 'doctor'} from saved doctors`}
                    onClick={() =>
                      removeSavedDoctorMutation.mutate(item.doctorId)
                    }
                  >
                    <Trash2
                      className="size-4 text-muted-foreground hover:text-destructive"
                      aria-hidden="true"
                    />
                  </Button>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </main>
  )
}
