/**
 * Note Form Fields Component
 * Contains the form input fields for note editing
 */

import type { NoteFormState } from './note-editor-state'
import { Input } from '@/components/ui/input'
import { TextInputs } from '@/components/ui/text-inputs'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/animate-ui/components/base/switch'

interface NoteFormFieldsProps {
  formState: NoteFormState
  patchFormState: (patch: NoteFormState) => void
}

export function NoteFormFields({
  formState,
  patchFormState,
}: NoteFormFieldsProps) {
  return (
    <div className="space-y-4">
      <div className="grid gap-1.5">
        <Label>Names</Label>
        <TextInputs
          values={formState.names || []}
          onChange={(names) => patchFormState({ names })}
          placeholder="e.g. welcome"
        />
      </div>

      <div className="grid gap-1.5">
        <Label htmlFor="description">Description</Label>
        <Input
          id="description"
          value={formState.description || ''}
          onChange={(e) => patchFormState({ description: e.target.value })}
          placeholder="What is this note is about?"
          className="rounded-xl"
        />
      </div>

      <div className="flex items-center gap-2 pt-2">
        <Switch
          id="preview"
          checked={formState.preview || false}
          onCheckedChange={(checked) => patchFormState({ preview: checked })}
        />
        <Label htmlFor="preview" className="cursor-pointer">
          Link Preview
        </Label>
      </div>
    </div>
  )
}
