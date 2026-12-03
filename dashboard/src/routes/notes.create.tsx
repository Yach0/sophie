import { createFileRoute } from '@tanstack/react-router'
import { useGroup } from '@/lib/group-context'
import { useNoteEditor } from '@/components/notes/use-note-editor'
import { NoteEdit } from '@/components/notes/note-edit'

export const Route = createFileRoute('/notes/create')({
  component: NoteCreatePage,
})

function NoteCreatePage() {
  const { selectedGroupId: selectedChatId } = useGroup()

  const {
    formState,
    patchFormState,
    html,
    setHtml,
    buttons,
    setButtons,
    getTelegramHTML,
    handleSave,
    isSaving,
  } = useNoteEditor({ noteId: null, chatId: selectedChatId })

  return (
    <NoteEdit
      isNew={true}
      noteId={null}
      formState={formState}
      patchFormState={patchFormState}
      html={html}
      setHtml={setHtml}
      buttons={buttons}
      setButtons={setButtons}
      getTelegramHTML={getTelegramHTML}
      onSave={handleSave}
      onDelete={() => {}}
      isSaving={isSaving}
    />
  )
}
