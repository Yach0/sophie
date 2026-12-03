import { createFileRoute } from '@tanstack/react-router'
import { useNoteEditor } from '@/components/notes/use-note-editor'
import { NoteEdit } from '@/components/notes/note-edit'
import { Loading } from '@/components/ui/loading'
import { RouteLoadingState } from '@/components/dashboard/route-state'
import { useNoteDetail } from '@/lib/notes-data'
import { prefetchStoredGroupNote } from '@/lib/notes'

export const Route = createFileRoute('/notes/$noteId')({
  component: NoteEditPage,
  loader: ({ params: { noteId }, context: { queryClient } }) => {
    if (noteId) {
      prefetchStoredGroupNote(queryClient, noteId)
    }
  },
})

function NoteEditPage() {
  const { noteId } = Route.useParams()
  const {
    data: note,
    isLoading,
    selectedGroupId: selectedChatId,
  } = useNoteDetail(noteId)

  const {
    formState,
    patchFormState,
    html,
    setHtml,
    buttons,
    setButtons,
    getTelegramHTML,
    handleSave,
    handleDelete,
    isSaving,
  } = useNoteEditor({ noteId, chatId: selectedChatId, initialNote: note })

  if (isLoading)
    return (
      <RouteLoadingState>
        <Loading />
      </RouteLoadingState>
    )
  if (!selectedChatId) return null

  return (
    <NoteEdit
      key={JSON.stringify({
        noteId,
        chatId: selectedChatId,
        text: note?.text || '',
        buttons: note?.buttons || [],
        names: note?.names || [],
        description: note?.description || '',
        preview: note?.preview || false,
      })}
      isNew={false}
      noteId={noteId}
      formState={formState}
      patchFormState={patchFormState}
      html={html}
      setHtml={setHtml}
      buttons={buttons}
      setButtons={setButtons}
      getTelegramHTML={getTelegramHTML}
      note={note}
      onSave={handleSave}
      onDelete={handleDelete}
      isSaving={isSaving}
    />
  )
}
