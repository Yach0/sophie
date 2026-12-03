import { useCallback } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { $api } from '@/lib/api'
import { handleMutationError } from '@/lib/api-utils'
import { Button } from '@/components/animate-ui/components/buttons/button'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/animate-ui/components/base/switch'
import { invalidateDisabledCommands } from '@/lib/disabling'
import { onMutationSuccess } from '@/lib/mutation-feedback'
import { usePermissions } from '@/hooks/use-permissions'

interface DisablingManagerProps {
  disabled: Array<string>
  disableable: Array<string>
  chatIid: string
}

export function DisablingManager({
  disabled,
  disableable,
  chatIid,
}: DisablingManagerProps) {
  const queryClient = useQueryClient()
  const { canManage } = usePermissions()

  const setDisabledMutation = $api.useMutation(
    'put',
    '/disabling/disabled/{chat_iid}',
    {
      onSuccess: onMutationSuccess('Commands updated successfully', () => {
        void invalidateDisabledCommands(queryClient, chatIid)
      }),
      onError: (error) =>
        handleMutationError(error, 'Failed to update commands'),
    },
  )

  const handleToggleCommand = useCallback(
    (cmd: string, shouldBeEnabled: boolean) => {
      const newDisabled = shouldBeEnabled
        ? disabled.filter((c) => c !== cmd)
        : [...disabled, cmd]

      setDisabledMutation.mutate({
        params: { path: { chat_iid: chatIid } },
        body: { disabled: newDisabled },
      })
    },
    [chatIid, disabled, setDisabledMutation],
  )

  const handleEnableAll = useCallback(() => {
    if (confirm('Are you sure you want to enable all commands?')) {
      setDisabledMutation.mutate({
        params: { path: { chat_iid: chatIid } },
        body: { disabled: [] },
      })
    }
  }, [chatIid, setDisabledMutation])

  const isPending = setDisabledMutation.isPending

  return (
    <div className="flex flex-col gap-6">
      {!canManage && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800 dark:border-amber-900 dark:bg-amber-950/50 dark:text-amber-200">
          You don't have permission to manage commands
        </div>
      )}

      {disabled.length > 0 && (
        <div className="flex justify-end">
          <Button
            onClick={handleEnableAll}
            disabled={isPending || !canManage}
            variant="outline"
          >
            Enable All Commands
          </Button>
        </div>
      )}

      <div className="grid gap-4">
        <div className="flex flex-col gap-2">
          <h2 className="text-xl font-semibold">Available Commands</h2>
          <p className="text-sm text-muted-foreground">
            Toggle commands on or off for your group
          </p>
        </div>

        {disableable.length === 0 ? (
          <div className="text-center py-8 text-muted-foreground border-2 border-dashed rounded-lg">
            No commands available
          </div>
        ) : (
          <div className="grid gap-3">
            {disableable.map((cmd: string) => {
              const isDisabled = disabled.includes(cmd)
              const isEnabled = !isDisabled

              return (
                <div
                  key={cmd}
                  className="flex items-center justify-between p-4 border rounded-lg hover:bg-accent/50 transition-colors"
                >
                  <div className="flex items-center gap-3">
                    <code className="px-2 py-1 bg-muted rounded text-sm font-mono">
                      /{cmd}
                    </code>
                  </div>

                  <div className="flex items-center gap-2">
                    <Switch
                      id={`cmd-${cmd}`}
                      checked={isEnabled}
                      onCheckedChange={(checked) =>
                        handleToggleCommand(cmd, checked)
                      }
                      disabled={isPending || !canManage}
                    />
                    <Label
                      htmlFor={`cmd-${cmd}`}
                      className="cursor-pointer text-sm"
                    >
                      {isEnabled ? 'Enabled' : 'Disabled'}
                    </Label>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>

      {disabled.length > 0 && (
        <div className="p-4 bg-muted/50 rounded-lg">
          <h3 className="text-sm font-medium mb-2">Currently Disabled:</h3>
          <div className="flex flex-wrap gap-2">
            {disabled.map((cmd: string) => (
              <code
                key={cmd}
                className="px-2 py-1 bg-background rounded text-sm font-mono"
              >
                /{cmd}
              </code>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
