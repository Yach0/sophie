import {
  IconEyeOff,
  IconMessageCircle,
  IconSettings,
  IconUsers,
} from '@tabler/icons-react'
import { useNotesAccessMode } from './use-notes-access-mode'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/animate-ui/primitives/base/dialog'
import { Loading } from '@/components/ui/loading'
import { Label } from '@/components/ui/label'
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group'

interface NotesSettingsDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  chatIid: string
}

interface NotesSettingsContentProps {
  chatIid: string
}

export function NotesSettingsContent({ chatIid }: NotesSettingsContentProps) {
  const { canChangeMode, handleModeChange, isLoading, mode } =
    useNotesAccessMode(chatIid)

  if (isLoading) {
    return (
      <div className="flex justify-center py-8">
        <Loading />
      </div>
    )
  }

  return (
    <div className="grid gap-4">
      <Label className="text-base font-semibold">Access Mode</Label>
      <RadioGroup
        value={mode}
        disabled={!canChangeMode}
        onValueChange={(value) => value && void handleModeChange(value)}
        className="gap-4"
      >
        <div className="flex items-start space-x-2">
          <RadioGroupItem value="group" id="mode-group" className="mt-1" />
          <Label htmlFor="mode-group" className="grid cursor-pointer gap-1.5">
            <span className="flex items-center gap-2 font-medium">
              <IconUsers className="size-4 text-muted-foreground" />
              Group Access
            </span>
            <span className="text-sm text-muted-foreground">
              Users can use /notes to get the list of notes directly in the
              group.
            </span>
          </Label>
        </div>

        <div className="flex items-start space-x-2">
          <RadioGroupItem value="dm" id="mode-dm" className="mt-1" />
          <Label htmlFor="mode-dm" className="grid cursor-pointer gap-1.5">
            <span className="flex items-center gap-2 font-medium">
              <IconMessageCircle className="size-4 text-muted-foreground" />
              DM Only
            </span>
            <span className="text-sm text-muted-foreground">
              Users using /notes will receive an invitation to Sophie's DM to
              access notes.
            </span>
          </Label>
        </div>

        <div className="flex items-start space-x-2">
          <RadioGroupItem value="hidden" id="mode-hidden" className="mt-1" />
          <Label htmlFor="mode-hidden" className="grid cursor-pointer gap-1.5">
            <span className="flex items-center gap-2 font-medium">
              <IconEyeOff className="size-4 text-muted-foreground" />
              Hidden (Admins Only)
            </span>
            <span className="text-sm text-muted-foreground">
              The /notes command will work only for admins.
            </span>
          </Label>
        </div>
      </RadioGroup>
    </div>
  )
}

export function NotesSettingsDialog({
  open,
  onOpenChange,
  chatIid,
}: NotesSettingsDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[425px]">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <IconSettings className="size-5" />
            Notes Settings
          </DialogTitle>
          <DialogDescription>
            Configure how users access notes in this group.
          </DialogDescription>
        </DialogHeader>

        <div className="py-4">
          <NotesSettingsContent chatIid={chatIid} />
        </div>
      </DialogContent>
    </Dialog>
  )
}
