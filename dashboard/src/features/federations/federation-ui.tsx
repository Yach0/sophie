import { useForm, useStore } from '@tanstack/react-form'
import { useMutation } from '@tanstack/react-query'
import { useId, useState } from 'react'
import { t } from 'ttag'
import type { ComponentProps } from 'react'
import type { ZodType } from 'zod'
import { Button } from '@/components/ui/button'
import { FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { getApiErrorMessage } from '@/shared/api/errors'
import { useLocale } from '@/shared/i18n'
import { ConfirmDialog } from '@/shared/ui/confirm-dialog'
import { EditorDialog } from '@/shared/ui/editor-dialog'

export function FederationError({ error }: { error: unknown }) {
  useLocale()
  return error ? <FieldError>{getApiErrorMessage(error)}</FieldError> : null
}

export function FederationInput({
  label,
  errors,
  ...props
}: ComponentProps<typeof Input> & {
  label: string
  errors?: Array<{ message?: string } | undefined>
}) {
  const id = useId()
  const invalid = Boolean(errors?.length)
  return (
    <div className="grid gap-1">
      <FieldLabel htmlFor={id}>{label}</FieldLabel>
      <Input
        {...props}
        id={id}
        aria-invalid={invalid}
        aria-describedby={invalid ? id + '-error' : undefined}
      />
      <FieldError id={id + '-error'} errors={errors} />
    </div>
  )
}

export function FederationTextEditor({
  title,
  label,
  submitLabel,
  initial = '',
  schema,
  onSave,
  onClose,
  options,
  description,
}: {
  title: string
  label: string
  submitLabel: string
  initial?: string
  schema: ZodType<string, string>
  onSave: (value: string) => Promise<unknown>
  onClose: () => void
  options?: Array<{ value: string; label: string }>
  description?: string
}) {
  useLocale()
  const listId = useId()
  const request = useMutation({ mutationFn: onSave, onSuccess: onClose })
  const form = useForm({
    defaultValues: { value: initial },
    onSubmit: async ({ value }) => {
      try {
        await request.mutateAsync(schema.parse(value.value))
      } catch {
        // Mutation state keeps the request error visible with the draft.
      }
    },
  })
  const dirty = useStore(form.store, (state) => !state.isDefaultValue)
  return (
    <EditorDialog
      className="max-w-lg"
      title={title}
      pending={request.isPending}
      dirty={dirty}
      onClose={onClose}
    >
      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault()
          void form.handleSubmit()
        }}
      >
        <fieldset className="grid gap-3" disabled={request.isPending}>
          {description && (
            <p className="text-sm text-muted-foreground">{description}</p>
          )}
          <form.Field name="value" validators={{ onSubmit: schema }}>
            {(field) => (
              <FederationInput
                label={label}
                value={field.state.value}
                onChange={(event) => field.handleChange(event.target.value)}
                errors={field.state.meta.errors}
                list={options?.length ? listId : undefined}
              />
            )}
          </form.Field>
          {options && (
            <datalist id={listId}>
              {options.map((option) => (
                <option
                  key={option.value}
                  value={option.value}
                  label={option.label}
                />
              ))}
            </datalist>
          )}
          <FederationError error={request.error} />
          <Button type="submit" className="justify-self-end">
            {request.isPending ? t`Saving…` : submitLabel}
          </Button>
        </fieldset>
      </form>
    </EditorDialog>
  )
}

export function FederationConfirm({
  label,
  title,
  description,
  action,
  disabled,
}: {
  label: string
  title: string
  description: string
  action: () => Promise<unknown>
  disabled?: boolean
}) {
  useLocale()
  const [open, setOpen] = useState(false)
  const request = useMutation({
    mutationFn: action,
    onSuccess: () => setOpen(false),
  })
  return (
    <>
      <Button
        size="sm"
        variant="destructive"
        disabled={disabled}
        onClick={() => {
          request.reset()
          setOpen(true)
        }}
      >
        {label}
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={setOpen}
        title={title}
        description={
          request.error ? getApiErrorMessage(request.error) : description
        }
        pending={request.isPending}
        destructive
        confirmLabel={label}
        onConfirm={() => request.mutate()}
      />
    </>
  )
}
