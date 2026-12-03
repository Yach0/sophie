/**
 * Notes List Container Component
 * Main notes list with empty states and action buttons
 */

import { useNavigate } from '@tanstack/react-router'
import { IconPlus, IconSettings } from '@tabler/icons-react'
import { NoteItemContent } from './note-item'
import type { NoteResponse } from '@/lib/telegram-media'
import type { ItemListItemProps } from '@/components/ui/items-list'
import { ItemsList } from '@/components/ui/items-list'
import { Button } from '@/components/animate-ui/components/buttons/button'
import { FabButtonGroup } from '@/components/ui/fab-button-group'

interface NotesListProps {
  notes: Array<NoteResponse> | undefined
  selectedChatId: string | null
  chatIid?: string
  activeNoteId?: string
  onStartEdit: (note: NoteResponse) => void
  onStartCreate: () => void
  isSidebar?: boolean
}

export function NotesListContainer({
  notes,
  selectedChatId,
  chatIid,
  activeNoteId,
  onStartEdit,
  onStartCreate,
  isSidebar,
}: NotesListProps) {
  return (
    <div className="flex flex-1 flex-col overflow-hidden">
      <NotesListHeader isSidebar={isSidebar} />

      <NotesListContent
        notes={notes}
        selectedChatId={selectedChatId}
        activeNoteId={activeNoteId}
        onStartEdit={onStartEdit}
        isSidebar={isSidebar}
      />

      <NotesListActions
        selectedChatId={selectedChatId}
        chatIid={chatIid}
        onStartCreate={onStartCreate}
      />
    </div>
  )
}

interface NotesListHeaderProps {
  isSidebar?: boolean
}

function NotesListHeader({ isSidebar }: NotesListHeaderProps) {
  if (isSidebar) return null

  return <h2 className="text-2xl font-bold mb-4 mt-6">Notes</h2>
}

interface NotesListContentProps {
  notes: Array<NoteResponse> | undefined
  selectedChatId: string | null
  activeNoteId?: string
  onStartEdit: (note: NoteResponse) => void
  isSidebar?: boolean
}

function NotesListContent({
  notes,
  selectedChatId,
  activeNoteId,
  onStartEdit,
  isSidebar,
}: NotesListContentProps) {
  const renderNoteItem = (props: ItemListItemProps<NoteResponse>) => {
    const { item: note, isActive } = props

    return (
      <NoteItemContent
        note={note}
        isActive={!!isActive}
        isLoading={false}
        isSidebar={isSidebar}
      />
    )
  }

  return (
    <div className="flex-1 overflow-y-auto pb-4">
      <ItemsList<NoteResponse>
        items={notes}
        activeItemId={activeNoteId}
        getItemId={(note) => note.id!}
        onItemClick={onStartEdit}
        renderItem={renderNoteItem}
        emptyState={
          <NotesListEmptyStates notes={notes} selectedChatId={selectedChatId} />
        }
      />
    </div>
  )
}

interface NotesListEmptyStatesProps {
  notes: Array<NoteResponse> | undefined
  selectedChatId: string | null
}

function NotesListEmptyStates({
  notes,
  selectedChatId,
}: NotesListEmptyStatesProps) {
  if (!selectedChatId) {
    return (
      <div className="flex h-64 items-center justify-center text-center text-muted-foreground">
        Select a group to manage notes
      </div>
    )
  }

  if (!notes?.length) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-muted-foreground">
        <p>No notes found</p>
      </div>
    )
  }

  return null
}

interface NotesListActionsProps {
  selectedChatId: string | null
  chatIid?: string
  onStartCreate: () => void
}

function NotesListActions({
  selectedChatId,
  chatIid,
  onStartCreate,
}: NotesListActionsProps) {
  const navigate = useNavigate()

  if (!selectedChatId) return null

  return (
    <>
      {/* Mobile FAB */}
      <FabButtonGroup className="lg:hidden lg:right-10 lg:bottom-10">
        <Button
          className="h-14 w-18 lg:w-auto lg:px-6 lg:gap-2 rounded-none bg-transparent text-white hover:bg-white/10"
          onClick={onStartCreate}
        >
          <IconPlus className="size-6" />
          <span className="hidden lg:inline">New Note</span>
        </Button>
      </FabButtonGroup>

      {/* Desktop Buttons */}
      <div className="hidden pt-2 pb-4 lg:flex flex-col gap-2">
        <Button
          onClick={onStartCreate}
          className="w-full justify-start gap-2 rounded-xl"
          size="lg"
        >
          <IconPlus size={18} />
          New Note
        </Button>
        {chatIid && (
          <Button
            onClick={() => navigate({ to: '/notes/settings' })}
            variant="ghost"
            className="w-full justify-start gap-2 rounded-xl text-muted-foreground hover:text-foreground"
            size="lg"
          >
            <IconSettings size={18} />
            Settings
          </Button>
        )}
      </div>
    </>
  )
}
