import {
  IconAlertCircle,
  IconBan,
  IconCircle,
  IconNote,
  IconRefresh,
  IconSettings,
  IconUserMinus,
  IconVolume,
  IconVolumeOff,
} from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import { t } from 'ttag'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Loading } from '@/components/ui/loading'
import { getApiErrorMessage } from '@/shared/api/errors'
import { useLocale } from '@/shared/i18n'
import { chatLogsQueryOptions } from './api'
import type { ChatLog } from './api'
import { classifyLogEvent, logPagination } from './logs'

const eventIcons = {
  unmute: [IconVolume, 'text-green-600 dark:text-green-400'],
  mute: [IconVolumeOff, 'text-orange-600 dark:text-orange-400'],
  ban: [IconBan, 'text-destructive'],
  kick: [IconUserMinus, 'text-destructive'],
  settings: [IconSettings, 'text-muted-foreground'],
  note: [IconNote, 'text-blue-600 dark:text-blue-400'],
  warn: [IconAlertCircle, 'text-yellow-700 dark:text-yellow-400'],
  default: [IconCircle, 'text-muted-foreground'],
} as const

function LogEntry({
  entry,
  dateFormat,
}: {
  entry: ChatLog
  dateFormat: Intl.DateTimeFormat
}) {
  useLocale()
  const [Icon, iconColor] = eventIcons[classifyLogEvent(entry.event)]
  const { user_name: userName, user_id: userId } = entry
  return (
    <li className="flex items-start gap-3 p-4">
      <Icon
        aria-hidden="true"
        size={20}
        className={iconColor + ' mt-0.5 shrink-0'}
      />
      <div className="min-w-0 flex-1 space-y-2">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <p className="font-medium wrap-anywhere">{entry.event_display}</p>
          <time
            dateTime={entry.timestamp}
            className="text-sm text-muted-foreground"
          >
            {dateFormat.format(new Date(entry.timestamp))}
          </time>
        </div>
        <Badge variant="outline">
          {userId ? t`${userName} · ID ${userId}` : t`Unknown user`}
        </Badge>
        {Object.keys(entry.details).length > 0 && (
          <details className="text-sm text-muted-foreground">
            <summary className="w-fit cursor-pointer">{t`Event details`}</summary>
            <pre className="mt-2 overflow-auto rounded-md bg-muted p-3 whitespace-pre-wrap wrap-anywhere">
              {JSON.stringify(entry.details, null, 2)}
            </pre>
          </details>
        )}
      </div>
    </li>
  )
}

interface LogsPanelProps {
  chatIid: string
  page: number
  limit: number
  onPageChange: (page: number) => void
}

export function LogsPanel({
  chatIid,
  page,
  limit,
  onPageChange,
}: LogsPanelProps) {
  const { locale } = useLocale()
  const offset = (page - 1) * limit
  const logs = useQuery(chatLogsQueryOptions(chatIid, { limit, offset }))
  const dateFormat = new Intl.DateTimeFormat(locale.replaceAll('_', '-'), {
    dateStyle: 'medium',
    timeStyle: 'short',
  })
  const pagination = logs.data && logPagination(logs.data)

  return (
    <section className="grid gap-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-xl font-semibold">{t`Activity log`}</h2>
        <Button
          type="button"
          variant="outline"
          disabled={logs.isFetching}
          onClick={() => void logs.refetch()}
        >
          <IconRefresh aria-hidden="true" />
          {t`Refresh`}
        </Button>
      </div>
      {logs.isPending && <Loading text={t`Loading activity…`} />}
      {logs.isError && (
        <p role="alert" className="text-sm text-destructive">
          {getApiErrorMessage(
            logs.error,
            t`Could not load activity. Use Refresh to try again.`,
          )}
        </p>
      )}
      {logs.data &&
        (logs.data.items.length ? (
          <ul className="divide-y rounded-lg border">
            {logs.data.items.map((entry) => (
              <LogEntry key={entry.id} entry={entry} dateFormat={dateFormat} />
            ))}
          </ul>
        ) : (
          <p className="rounded-lg border border-dashed p-6 text-center text-muted-foreground">
            {logs.data.total
              ? t`There are no events on this page.`
              : t`There is no activity for this chat yet.`}
          </p>
        ))}
      {pagination && (
        <nav
          aria-label={t`Activity log pagination`}
          className="flex flex-wrap items-center justify-between gap-3"
        >
          <p className="text-sm text-muted-foreground" aria-live="polite">
            {t`Showing ${pagination.first}–${pagination.last} of ${pagination.total}`}
          </p>
          <div className="flex gap-2">
            <Button
              type="button"
              variant="outline"
              disabled={!pagination.canGoBack}
              onClick={() => onPageChange(page - 1)}
            >
              {t`Previous`}
            </Button>
            <Button
              type="button"
              variant="outline"
              disabled={!pagination.canGoForward}
              onClick={() => onPageChange(page + 1)}
            >
              {t`Next`}
            </Button>
          </div>
        </nav>
      )}
    </section>
  )
}
