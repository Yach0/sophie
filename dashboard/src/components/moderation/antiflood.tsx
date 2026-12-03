import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  ModerationCard,
  ModerationInfoCard,
  ModerationModuleHeader,
} from './shared'
import type { FormEvent } from 'react'
import { Switch } from '@/components/animate-ui/components/base/switch'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Loading } from '@/components/ui/loading'
import { $api } from '@/lib/api'
import { handleMutationError } from '@/lib/api-utils'
import { useGroup } from '@/lib/group-context'
import { onMutationSuccess } from '@/lib/mutation-feedback'

export function Antiflood() {
  const { selectedGroupId, isLoading } = useGroup()

  return (
    <div className="space-y-6">
      <ModerationModuleHeader
        title="Antiflood"
        description="Prevent spam and message flooding by limiting message frequency"
      />
      {isLoading ? (
        <Loading />
      ) : selectedGroupId ? (
        <AntifloodForm key={selectedGroupId} chatIid={selectedGroupId} />
      ) : (
        <p className="text-muted-foreground">
          Select a group to view its settings.
        </p>
      )}
    </div>
  )
}

function AntifloodForm({ chatIid }: { chatIid: string }) {
  const queryClient = useQueryClient()
  const params = { path: { chat_iid: chatIid } }
  const query = $api.queryOptions('get', '/antiflood/{chat_iid}', { params })
  const { data: settings, isPending, isError } = useQuery(query)
  const [enabledDraft, setEnabledDraft] = useState<boolean>()
  const [countDraft, setCountDraft] = useState<string>()
  const save = $api.useMutation('put', '/antiflood/{chat_iid}', {
    onSuccess: async (updatedSettings) => {
      await queryClient.cancelQueries({ queryKey: query.queryKey })
      queryClient.setQueryData(query.queryKey, updatedSettings)
      setEnabledDraft(undefined)
      setCountDraft(undefined)
      onMutationSuccess('Antiflood settings saved')()
    },
    onError: (error) =>
      handleMutationError(error, 'Failed to save antiflood settings'),
  })

  if (isPending) return <Loading />
  if (isError) return <p role="alert">Could not load antiflood settings.</p>

  const enabled = enabledDraft ?? settings.enabled
  const { actions } = settings
  const count = countDraft ?? String(settings.message_count)
  const messageCount = Number(count)
  const canSave =
    Number.isInteger(messageCount) &&
    messageCount >= 1 &&
    messageCount <= 100 &&
    (enabled !== settings.enabled || messageCount !== settings.message_count) &&
    !save.isPending

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!canSave) return
    save.mutate({
      params,
      body: { enabled, message_count: messageCount, actions },
    })
  }

  return (
    <>
      <ModerationCard>
        <form className="space-y-6" onSubmit={handleSubmit}>
          <div className="flex items-center justify-between">
            <Label id="antiflood-enabled-label">Enable Antiflood</Label>
            <Switch
              aria-labelledby="antiflood-enabled-label"
              checked={enabled}
              onCheckedChange={setEnabledDraft}
              disabled={save.isPending}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="antiflood-count">Message threshold</Label>
            <Input
              id="antiflood-count"
              type="number"
              min={1}
              max={100}
              required
              value={count}
              onChange={(event) => setCountDraft(event.target.value)}
              disabled={save.isPending}
              className="w-24"
            />
            <p className="text-sm text-muted-foreground">
              Consecutive messages that trigger antiflood. Sophie uses a fixed
              30-second window.
            </p>
          </div>
          <Button type="submit" disabled={!canSave}>
            {save.isPending ? 'Saving…' : 'Save settings'}
          </Button>
        </form>
      </ModerationCard>
      <ModerationInfoCard title="Antiflood action">
        <p>
          {settings.actions[0]?.name.replaceAll('_', ' ') ??
            'Mute for 30 minutes'}
        </p>
        <p>
          Use <code>/antiflood_action</code> in Telegram to change the action.
        </p>
      </ModerationInfoCard>
    </>
  )
}
