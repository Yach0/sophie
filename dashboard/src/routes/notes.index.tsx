import { createFileRoute } from '@tanstack/react-router'
import { normalizeNotesResponse } from '@/components/notes/normalize-notes-response'
import { NotesList } from '@/components/notes/notes-list'
import { Loading } from '@/components/ui/loading'
import { RoutePlaceholderState } from '@/components/dashboard/route-state'
import { useNotesNavigation } from '@/components/notes/use-notes-navigation'
import { useNotesList } from '@/lib/notes-data'

export const Route = createFileRoute('/notes/')({
  component: NotesIndex,
})

function NotesIndex() {
  const {
    data: notes,
    isLoading,
    selectedGroupId: selectedChatId,
  } = useNotesList()
  const { handleStartEdit, handleStartCreate } =
    useNotesNavigation(selectedChatId)
  const normalizedNotes = normalizeNotesResponse(notes)

  if (isLoading) return <Loading />

  return (
    <>
      <div className="lg:hidden">
        <NotesList
          notes={normalizedNotes}
          selectedChatId={selectedChatId}
          onStartEdit={handleStartEdit}
          onStartCreate={handleStartCreate}
        />
      </div>
      <RoutePlaceholderState title="Select a note from the list to view or edit" />
    </>
  )
}
