import { useCallback, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { IconDeviceFloppy, IconTrash } from '@tabler/icons-react'
import type { Readable, Writable } from 'openapi-typescript-helpers'
import type { components } from '@/lib/api-schema'
import { $api } from '@/lib/api'
import { handleMutationError } from '@/lib/api-utils'
import { invalidateRules } from '@/lib/rules'
import {
  TelegramEditorMediaProvider,
  TelegramMarkdownEditor,
  editorButtonsToApi,
  useTelegramEditor,
} from '@/components/telegram-editor'
import { ChatBubble } from '@/components/chat-bubble'
import { Button } from '@/components/animate-ui/components/buttons/button'
import { ButtonGroupSeparator } from '@/components/ui/button-group'
import { FabButtonGroup } from '@/components/ui/fab-button-group'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/animate-ui/components/base/switch.tsx'
import { usePermissions } from '@/hooks/use-permissions'

type RulesResponse = Readable<components['schemas']['RulesResponse']>
type RulesPayload = Writable<components['schemas']['RulesPayload']>

interface RulesEditorProps {
  rules: RulesResponse | undefined
  chatIid: string
}

export function RulesEditor({ rules, chatIid }: RulesEditorProps) {
  const queryClient = useQueryClient()
  const { canManage } = usePermissions()
  const { html, setHtml, getTelegramHTML, buttons, setButtons } =
    useTelegramEditor(rules?.text || '', rules?.buttons || [])
  const [preview, setPreview] = useState(() => rules?.preview || false)

  const updateMutation = $api.useMutation('put', '/rules/{chat_iid}', {
    onSuccess: () => {
      void invalidateRules(queryClient, chatIid)
      toast.success('Rules updated successfully')
    },
    onError: (error) => handleMutationError(error, 'Failed to update rules'),
  })

  const handleSave = useCallback(() => {
    if (!chatIid) return

    const payload: RulesPayload = {
      text: getTelegramHTML() || null,
      buttons: editorButtonsToApi(buttons),
      preview: preview,
    }

    updateMutation.mutate({
      params: { path: { chat_iid: chatIid } },
      body: payload,
    })
  }, [chatIid, getTelegramHTML, buttons, preview, updateMutation])

  const handleClear = useCallback(() => {
    if (!chatIid) return
    if (confirm('Are you sure you want to clear all rules?')) {
      updateMutation.mutate({
        params: { path: { chat_iid: chatIid } },
        body: {
          text: null,
          buttons: [],
          preview: false,
        },
      })
    }
  }, [chatIid, updateMutation])

  const isSaving = updateMutation.isPending

  return (
    <TelegramEditorMediaProvider>
      <div className="flex flex-col gap-6 pb-24">
        <div className="grid gap-1.5">
          {/* Message Preview */}
          <div className="grid gap-1.5">
            <Label>Preview</Label>
            <div className="relative flex min-h-37.5 items-center justify-center overflow-hidden rounded-2xl border bg-slate-50 p-4 dark:bg-slate-900/50">
              <ChatBubble
                content={getTelegramHTML()}
                isUser={false}
                timestamp="12:00"
                avatarUrl="/sophie.jpg"
                buttons={buttons}
              />
            </div>
          </div>

          <div className="overflow-hidden">
            <TelegramMarkdownEditor
              value={html}
              onChange={setHtml}
              buttons={buttons}
              onButtonsChange={setButtons}
            />
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Switch id="preview" checked={preview} onCheckedChange={setPreview} />
          <Label htmlFor="preview" className="cursor-pointer">
            Enable link preview
          </Label>
        </div>

        {/* FAB Buttons */}
        <FabButtonGroup className="lg:right-10 lg:bottom-10">
          <Button
            onClick={handleClear}
            disabled={isSaving || !canManage}
            variant="ghost"
            size="icon"
            className="h-14 w-14 lg:w-auto lg:px-6 lg:gap-2 text-destructive hover:bg-destructive/10"
          >
            <IconTrash size={24} />
            <span className="hidden lg:inline">Clear</span>
          </Button>
          <ButtonGroupSeparator />
          <Button
            onClick={handleSave}
            disabled={isSaving || !canManage}
            variant="ghost"
            size="icon"
            className="h-14 w-14 lg:w-auto lg:px-6 lg:gap-2 text-white"
          >
            <IconDeviceFloppy size={24} />
            <span className="hidden lg:inline">Save</span>
          </Button>
        </FabButtonGroup>
      </div>
    </TelegramEditorMediaProvider>
  )
}
