import { useId, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import type { ComponentProps } from 'react'
import { Button } from '@/components/ui/button'
import { FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { getApiErrorMessage } from '@/shared/api/errors'
import { useLocale } from '@/shared/i18n'
import { ConfirmDialog } from '@/shared/ui/confirm-dialog'

export function RequestError({ error }: { error: unknown }) {
  useLocale()
  return error ? <FieldError>{getApiErrorMessage(error)}</FieldError> : null
}

export function LabeledInput({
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
    <div className="grid min-w-0 gap-1.5">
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

export function Choice<Value extends string>({
  label,
  items,
  value,
  onChange,
  disabled,
}: {
  label: string
  items: ReadonlyArray<Value | { value: Value; label: string }>
  value: Value
  onChange: (value: Value) => void
  disabled?: boolean
}) {
  const id = useId()
  return (
    <div className="grid min-w-0 gap-1.5">
      <FieldLabel htmlFor={id}>{label}</FieldLabel>
      <select
        id={id}
        className="h-9 w-full min-w-0 rounded-md border border-input bg-background px-2 text-sm focus-visible:outline-ring disabled:opacity-50"
        value={value}
        disabled={disabled}
        onChange={(event) => {
          const selected = items.find(
            (item) =>
              (typeof item === 'string' ? item : item.value) ===
              event.target.value,
          )
          if (selected !== undefined)
            onChange(typeof selected === 'string' ? selected : selected.value)
        }}
      >
        {items.map((item) => {
          const key = typeof item === 'string' ? item : item.value
          return (
            <option key={key} value={key}>
              {typeof item === 'string' ? item : item.label}
            </option>
          )
        })}
      </select>
    </div>
  )
}

export function ConfirmAction({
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
  const mutation = useMutation({
    mutationFn: action,
    onSuccess: () => setOpen(false),
  })
  return (
    <>
      <Button
        type="button"
        size="sm"
        variant="destructive"
        disabled={disabled}
        onClick={() => {
          mutation.reset()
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
          mutation.error ? getApiErrorMessage(mutation.error) : description
        }
        confirmLabel={label}
        destructive
        pending={mutation.isPending}
        onConfirm={() => mutation.mutate()}
      />
    </>
  )
}
