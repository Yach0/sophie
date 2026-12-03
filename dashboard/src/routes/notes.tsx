import { Outlet, createFileRoute } from '@tanstack/react-router'
import { normalizeNotesResponse } from '@/components/notes/normalize-notes-response'
import { NotesList } from '@/components/notes/notes-list'
import { Loading } from '@/components/ui/loading'
import { useNotesNavigation } from '@/components/notes/use-notes-navigation'
import { ModuleChips } from '@/components/dashboard/module-chips'
import { RouteLoadingState } from '@/components/dashboard/route-state'
import { SplitViewShell } from '@/components/dashboard/split-view-shell'
import { useActiveNoteId } from '@/hooks/use-route-note'
import { useNotesList } from '@/lib/notes-data'
import { prefetchStoredGroupNotes } from '@/lib/notes'

export const Route = createFileRoute('/notes')({
  component: NotesLayout,
  loader: ({ context: { queryClient } }) => {
    prefetchStoredGroupNotes(queryClient)
  },
})

function NotesLayout() {
  const { data, isLoading, selectedGroupId: selectedChatId } = useNotesList()
  const noteId = useActiveNoteId()
  const { handleStartEdit, handleStartCreate } =
    useNotesNavigation(selectedChatId)
  const notes = normalizeNotesResponse(data)

  if (isLoading)
    return (
      <SplitViewShell header={<ModuleChips />} sidebar={null}>
        <RouteLoadingState>
          <Loading />
        </RouteLoadingState>
      </SplitViewShell>
    )

  return (
    <SplitViewShell
      header={<ModuleChips />}
      sidebar={
        <NotesList
          notes={notes}
          selectedChatId={selectedChatId}
          chatIid={selectedChatId ?? ''}
          activeNoteId={noteId ?? undefined}
          onStartEdit={handleStartEdit}
          onStartCreate={handleStartCreate}
          isSidebar
        />
      }
    >
      <Outlet />
    </SplitViewShell>
  )
}
