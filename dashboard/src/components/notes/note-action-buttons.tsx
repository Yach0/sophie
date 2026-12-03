/**
 * Note Action Buttons Component
 * Contains the save and delete buttons for note editing
 */

import { IconDeviceFloppy, IconTrash } from '@tabler/icons-react'
import { Button } from '@/components/animate-ui/components/buttons/button'
import { ButtonGroupSeparator } from '@/components/ui/button-group'
import { FabButtonGroup } from '@/components/ui/fab-button-group'

interface NoteActionButtonsProps {
  isNew: boolean
  noteId: string | null
  isSaving: boolean
  onSave: () => void
  onDelete: (noteId: string) => void
}

export function NoteActionButtons({
  isNew,
  noteId,
  isSaving,
  onSave,
  onDelete,
}: NoteActionButtonsProps) {
  return (
    <FabButtonGroup className="lg:right-10 lg:bottom-10">
      {!isNew && noteId && (
        <>
          <Button
            variant="ghost"
            size="icon"
            className="h-14 w-14 lg:w-auto lg:px-6 lg:gap-2 text-destructive hover:bg-destructive/10"
            onClick={() => onDelete(noteId)}
          >
            <IconTrash size={24} />
            <span className="hidden lg:inline">Delete</span>
          </Button>
          <ButtonGroupSeparator />
        </>
      )}
      <Button
        variant="ghost"
        size="icon"
        onClick={onSave}
        disabled={isSaving}
        className="h-14 w-14 lg:w-auto lg:px-6 lg:gap-2 text-white"
      >
        <IconDeviceFloppy size={24} />
        <span className="hidden lg:inline">Save</span>
      </Button>
    </FabButtonGroup>
  )
}
