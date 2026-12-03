import { NotesListContainer } from './notes-list-container'
import type { NoteResponse } from '@/lib/telegram-media'

interface NotesListProps {
  notes: Array<NoteResponse> | undefined
  selectedChatId: string | null
  chatIid?: string
  activeNoteId?: string
  onStartEdit: (note: NoteResponse) => void
  onStartCreate: () => void
  isSidebar?: boolean
}

export function NotesList(props: NotesListProps) {
  return <NotesListContainer {...props} />
}
