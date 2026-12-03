import { createFileRoute } from '@tanstack/react-router'
import {
  IconAlertCircle,
  IconBan,
  IconCircle,
  IconClock,
  IconNote,
  IconSettings,
  IconUserMinus,
  IconVolume,
  IconVolumeOff,
} from '@tabler/icons-react'
import type { components } from '@/lib/api-schema'
import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import { useGroup } from '@/lib/group-context'
import { $api } from '@/lib/api'
import { Loading } from '@/components/ui/loading'
import { ModuleChips } from '@/components/dashboard/module-chips'

export const Route = createFileRoute('/logging')({
  component: LoggingPage,
})

type Log = components['schemas']['LogResponse']
type GroupedLogs = Record<string, Array<Log>>

function LogIcon({ event }: { event: string }) {
  const iconSize = 20
  if (event.includes('ban'))
    return <IconBan size={iconSize} className="text-red-500" />
  if (event.includes('mute'))
    return <IconVolumeOff size={iconSize} className="text-orange-500" />
  if (event.includes('unmute'))
    return <IconVolume size={iconSize} className="text-green-500" />
  if (event.includes('kick'))
    return <IconUserMinus size={iconSize} className="text-red-400" />
  if (event.includes('note'))
    return <IconNote size={iconSize} className="text-blue-500" />
  if (event.includes('rule') || event.includes('settings'))
    return <IconSettings size={iconSize} className="text-zinc-500" />
  if (event.includes('warn'))
    return <IconAlertCircle size={iconSize} className="text-yellow-500" />

  return <IconCircle size={iconSize} className="text-muted-foreground" />
}

export function LoggingPage() {
  const { selectedGroupId, isResolvingSelectedGroup } = useGroup()

  const {
    data: logs,
    isLoading,
    error,
  } = $api.useQuery(
    'get',
    '/logging/{chat_iid}',
    {
      params: {
        path: { chat_iid: selectedGroupId ?? '' },
      },
    },
    {
      enabled: !!selectedGroupId,
    },
  )

  if (isResolvingSelectedGroup) {
    return (
      <DashboardShell header={<ModuleChips />}>
        <div className="flex h-100 flex-col items-center justify-center gap-2 border border-dashed">
          <Loading />
        </div>
      </DashboardShell>
    )
  }

  if (!selectedGroupId) {
    return (
      <DashboardShell header={<ModuleChips />}>
        <div className="flex h-100 flex-col items-center justify-center gap-2 border border-dashed">
          <p className="text-muted-foreground">
            Please select a group to view logs
          </p>
        </div>
      </DashboardShell>
    )
  }

  const groupedLogs = logs?.reduce<GroupedLogs>((acc, log) => {
    const date = new Date(log.timestamp).toLocaleDateString(undefined, {
      weekday: 'long',
      year: 'numeric',
      month: 'long',
      day: 'numeric',
    })
    if (!acc[date]) {
      acc[date] = []
    }
    acc[date].push(log)
    return acc
  }, {})

  return (
    <DashboardShell header={<ModuleChips />}>
      <div className="w-full py-6">
        {isLoading ? (
          <Loading />
        ) : error ? (
          <div className="flex h-100 flex-col items-center justify-center gap-2 border border-dashed border-destructive/50">
            <p className="text-destructive">
              Error loading logs. Please try again later.
            </p>
          </div>
        ) : groupedLogs && Object.keys(groupedLogs).length > 0 ? (
          <div className="space-y-10">
            {Object.entries(groupedLogs).map(([date, logsByDate]) => (
              <section key={date} className="relative">
                <div className="mb-4 flex items-center gap-3">
                  <div className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    {date}
                  </div>
                  <div className="h-px flex-1 bg-border" />
                </div>

                <div className="space-y-4">
                  {logsByDate.map((log) => (
                    <div
                      key={log.id}
                      className="flex items-start gap-4 border-b border-border/60 pb-4 last:border-b-0 last:pb-0"
                    >
                      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-border/70 bg-transparent">
                        <LogIcon event={log.event} />
                      </div>
                      <div className="flex-1 space-y-1 pt-0.5">
                        <div className="flex items-center justify-between gap-4">
                          <p className="font-medium text-foreground">
                            {log.event_display}
                          </p>
                          <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                            <IconClock size={12} />
                            <time>
                              {new Intl.DateTimeFormat(undefined, {
                                hour: '2-digit',
                                minute: '2-digit',
                              }).format(new Date(log.timestamp))}
                            </time>
                          </div>
                        </div>
                        <p className="text-sm text-muted-foreground">
                          By{' '}
                          <span className="font-semibold text-foreground">
                            {log.user_name}
                          </span>
                          <span className="ml-1 text-xs opacity-70">
                            (ID: {log.user_id})
                          </span>
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            ))}
          </div>
        ) : (
          <div className="flex h-100 flex-col items-center justify-center gap-2 border border-dashed">
            <p className="text-muted-foreground">
              No activity logs found for this group
            </p>
          </div>
        )}
      </div>
    </DashboardShell>
  )
}
