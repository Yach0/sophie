import { NoteActionButtons } from './note-action-buttons'
import { NoteFormFields } from './note-form-fields'
import { NotePreview } from './note-preview'
import { NoteContentEditor } from './note-content-editor'
import type { MessageButton } from '@/components/telegram-editor/types'
import type { NoteFormState } from './note-editor-state'
import type { NoteWithResolvedMedia } from '@/lib/telegram-media'
import { TelegramEditorMediaProvider } from '@/components/telegram-editor'
import { Label } from '@/components/ui/label'

interface NoteEditProps {
  isNew: boolean
  noteId: string | null
  formState: NoteFormState
  patchFormState: (patch: NoteFormState) => void
  html: string
  setHtml: (html: string) => void
  buttons: Array<MessageButton>
  setButtons: (buttons: Array<MessageButton>) => void
  getTelegramHTML: () => string
  note?: NoteWithResolvedMedia | null
  onSave: () => void
  onDelete: (name: string) => void
  isSaving: boolean
}

export function NoteEdit({
  isNew,
  noteId,
  formState,
  patchFormState,
  html,
  setHtml,
  buttons,
  setButtons,
  getTelegramHTML,
  note,
  onSave,
  onDelete,
  isSaving,
}: NoteEditProps) {
  return (
    <TelegramEditorMediaProvider resolvedMedia={note?.resolved_media}>
      <div className="flex flex-1 flex-col overflow-hidden">
        <NoteActionButtons
          isNew={isNew}
          noteId={noteId}
          isSaving={isSaving}
          onSave={onSave}
          onDelete={onDelete}
        />

        <div className="flex-1 overflow-y-auto">
          <div className="flex flex-col gap-6 p-4 pb-24">
            <div className="space-y-1">
              <Label className="text-xs tracking-wider text-muted-foreground">
                Preview
              </Label>
              <NotePreview
                html={getTelegramHTML()}
                buttons={buttons}
                resolvedMedia={note?.resolved_media}
                mediaId={note?.file?.id}
                contentType={note?.file?.type}
              />
            </div>

            <div className="space-y-4">
              <NoteFormFields
                formState={formState}
                patchFormState={patchFormState}
              />

              <NoteContentEditor
                html={html}
                setHtml={setHtml}
                buttons={buttons}
                setButtons={setButtons}
                resolvedMedia={note?.resolved_media}
                readOnly={note?.file?.type === 'sticker'}
              />
            </div>
          </div>
        </div>
      </div>
    </TelegramEditorMediaProvider>
  )
}
