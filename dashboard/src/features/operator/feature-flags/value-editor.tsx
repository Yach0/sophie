import { useForm } from '@tanstack/react-form'
import { t } from 'ttag'
import { Switch } from '@/components/animate-ui/components/base/switch'
import { FieldError } from '@/components/ui/field'
import { useLocale } from '@/shared/i18n'
import { Choice, LabeledInput, RequestError } from '../ui'
import { describeValue, flagValueSchema } from './flag-data'
import type { Flag, FlagValue } from './flag-data'

export function FlagValueInput({
  flag,
  value,
  label,
  onChange,
  onBlur,
  disabled,
  errors,
}: {
  flag: Flag
  value: string
  label: string
  onChange: (value: string) => void
  onBlur?: () => void
  disabled?: boolean
  errors?: Array<{ message?: string } | undefined>
}) {
  useLocale()
  if (typeof flag.default === 'boolean') {
    return (
      <div className="grid gap-1">
        <span className="text-sm font-medium">{label}</span>
        <div className="flex items-center gap-2 text-sm">
          <Switch
            nativeButton
            type="button"
            checked={value === 'true'}
            disabled={disabled}
            onCheckedChange={(checked) => onChange(String(checked))}
            aria-label={label}
          />
          {describeValue(value === 'true')}
        </div>
        <FieldError errors={errors} />
      </div>
    )
  }
  if (flag.allowed_values) {
    const choices = flag.allowed_values.map((item) => ({
      value: item,
      label:
        item || (flag.value_kind === 'ai_model' ? t`Mode default` : t`Default`),
    }))
    if (!choices.some((item) => item.value === value))
      choices.unshift({ value, label: value || t`Empty` })
    return (
      <div className="grid gap-1">
        <Choice
          label={label}
          value={value}
          onChange={onChange}
          items={choices}
          disabled={disabled}
        />
        <FieldError errors={errors} />
      </div>
    )
  }
  return (
    <LabeledInput
      label={label}
      type={typeof flag.default === 'number' ? 'number' : 'text'}
      step="any"
      value={value}
      onChange={(event) => onChange(event.target.value)}
      onBlur={onBlur}
      disabled={disabled}
      errors={errors}
    />
  )
}

export function InlineFlagValue({
  flag,
  value,
  onSave,
  pending,
  error,
}: {
  flag: Flag
  value: FlagValue
  onSave: (value: FlagValue) => Promise<unknown>
  pending: boolean
  error: unknown
}) {
  useLocale()
  const schema = flagValueSchema(flag)
  const form = useForm({
    defaultValues: { value: String(value) },
    onSubmit: async ({ value: draft }) => {
      const result = schema.safeParse(draft.value)
      if (!result.success || result.data === value) return
      try {
        await onSave(result.data)
      } catch {
        form.reset()
      }
    },
  })
  const immediate =
    typeof flag.default === 'boolean' || Boolean(flag.allowed_values)
  const name = flag.name
  return (
    <form
      className="grid gap-1"
      noValidate
      onSubmit={(event) => {
        event.preventDefault()
        if (!pending) void form.handleSubmit()
      }}
    >
      <form.Field name="value" validators={{ onSubmit: schema }}>
        {(field) => (
          <FlagValueInput
            flag={flag}
            label={t`Value for ${name}`}
            value={field.state.value}
            disabled={pending}
            errors={field.state.meta.errors}
            onChange={(next) => {
              field.handleChange(next)
              if (immediate) void form.handleSubmit()
            }}
            onBlur={() => {
              if (!pending && field.state.value !== String(value))
                void form.handleSubmit()
            }}
          />
        )}
      </form.Field>
      <RequestError error={error} />
    </form>
  )
}
