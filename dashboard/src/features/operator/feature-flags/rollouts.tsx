import { useForm, useStore } from '@tanstack/react-form'
import { msgid, ngettext, t } from 'ttag'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Card } from '@/components/ui/card'
import { $api } from '@/shared/api/client'
import { useLocale } from '@/shared/i18n'
import { EditorDialog } from '@/shared/ui/editor-dialog'
import { Choice, ConfirmAction, LabeledInput, RequestError } from '../ui'
import {
  describeValue,
  percentageSchema,
  rolloutSchema,
  useInvalidateFlags,
} from './flag-data'
import { FlagValueInput } from './value-editor'
import type { Flag, Rollout } from './flag-data'

function RolloutSummary({ rollout }: { rollout: Rollout }) {
  const { locale } = useLocale()
  const days = rollout.duration_days
  const target = rollout.target_percentage
  const start = rollout.start_percentage
  const started = new Date(rollout.started_at).toLocaleString(
    locale.replaceAll('_', '-'),
  )
  const value = describeValue(rollout.value)
  const percentage = rollout.current_percentage
  return (
    <div className="grid gap-1 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <Badge>{t`${percentage}% active`}</Badge>
        {days !== null && (
          <Badge variant="outline">
            {ngettext(
              msgid`${start}% to ${target}% over ${days} day`,
              `${start}% to ${target}% over ${days} days`,
              days,
            )}
          </Badge>
        )}
      </div>
      <p className="text-muted-foreground">{t`Value: ${value} · Started ${started}`}</p>
    </div>
  )
}

function RemoveRollout({
  feature,
  disabled,
}: {
  feature: string
  disabled?: boolean
}) {
  useLocale()
  const invalidate = useInvalidateFlags()
  const remove = $api.useMutation(
    'delete',
    '/v1/operator/feature-flags/{feature}/rollout',
    { onSuccess: invalidate },
  )
  return (
    <ConfirmAction
      label={t`Delete rollout`}
      title={t`Delete rollout for ${feature}?`}
      description={t`Chats that already received the rollout keep their assigned values.`}
      disabled={disabled}
      action={() => remove.mutateAsync({ params: { path: { feature } } })}
    />
  )
}

export function ActiveRollouts({
  rollouts,
  onEdit,
}: {
  rollouts: Array<Rollout>
  onEdit: (feature: string) => void
}) {
  useLocale()
  return (
    <section className="grid gap-2">
      <h3 className="font-semibold">{t`Active rollouts`}</h3>
      {!rollouts.length && (
        <p className="text-sm text-muted-foreground">{t`No active rollouts.`}</p>
      )}
      {rollouts.map((rollout) => (
        <Card
          key={rollout.feature}
          className="flex-row flex-wrap items-center justify-between gap-3 p-3"
        >
          <div className="min-w-0 space-y-1">
            <code className="break-all font-medium">{rollout.feature}</code>
            <RolloutSummary rollout={rollout} />
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              size="sm"
              variant="outline"
              onClick={() => onEdit(rollout.feature)}
            >{t`Edit rollout`}</Button>
            <RemoveRollout feature={rollout.feature} />
          </div>
        </Card>
      ))}
    </section>
  )
}

export function RolloutEditor({
  flag,
  current,
  onClose,
}: {
  flag: Flag
  current?: Rollout
  onClose: () => void
}) {
  useLocale()
  const invalidate = useInvalidateFlags()
  const set = $api.useMutation(
    'put',
    '/v1/operator/feature-flags/{feature}/rollout',
    { onSuccess: invalidate },
  )
  const bump = $api.useMutation(
    'post',
    '/v1/operator/feature-flags/{feature}/rollout/bump',
    { onSuccess: invalidate },
  )
  const feature = flag.name
  const params = { path: { feature } }
  const timed = current?.duration_days != null
  const schema = rolloutSchema(flag)
  const defaults: typeof schema._input = {
    type: timed ? 'timed' : 'instant',
    value: String(current?.value ?? flag.default),
    percentage: String(current?.current_percentage ?? 10),
    days: String(current?.duration_days ?? 7),
  }
  const form = useForm({
    defaultValues: defaults,
    validators: { onSubmit: schema },
    onSubmit: async ({ value }) => {
      const draft = schema.parse(value)
      const body =
        draft.type === 'timed'
          ? { value: draft.value, days: draft.days }
          : { value: draft.value, percentage: draft.percentage }
      try {
        await set.mutateAsync({ params, body })
        onClose()
      } catch {
        // Mutation state keeps the request error visible with the draft.
      }
    },
  })
  const bumpSchema = percentageSchema()
  const bumpForm = useForm({
    defaultValues: { percentage: '10' },
    onSubmit: ({ value }): void =>
      bump.mutate(
        {
          params,
          body: { percentage: bumpSchema.parse(value.percentage) },
        },
        { onSuccess: () => bumpForm.reset() },
      ),
  })
  const pending = set.isPending || bump.isPending

  const dirty = useStore(form.store, (state) => !state.isDefaultValue)
  const bumpDirty = useStore(bumpForm.store, (state) => !state.isDefaultValue)
  return (
    <EditorDialog
      title={t`Rollout for ${feature}`}
      onClose={onClose}
      dirty={dirty || (current != null && bumpDirty)}
      pending={pending}
    >
      <p className="text-sm text-muted-foreground">{t`Chats receive the rollout value based on a stable assignment. Chats that receive it keep that value if you lower the percentage or delete the rollout.`}</p>
      {current && <RolloutSummary rollout={current} />}
      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault()
          void form.handleSubmit()
        }}
      >
        <fieldset className="grid gap-3" disabled={pending}>
          <form.Field name="value">
            {(field) => (
              <FlagValueInput
                flag={flag}
                label={t`Rollout value`}
                value={field.state.value}
                onChange={field.handleChange}
                errors={field.state.meta.errors}
              />
            )}
          </form.Field>
          <form.Field name="type">
            {(field) => (
              <Choice
                label={t`Schedule`}
                value={field.state.value}
                onChange={field.handleChange}
                items={[
                  { value: 'instant', label: t`Instant percentage` },
                  { value: 'timed', label: t`Timed ramp to 100%` },
                ]}
              />
            )}
          </form.Field>
          <form.Subscribe selector={(state) => state.values.type}>
            {(type) =>
              type === 'timed' ? (
                <form.Field name="days">
                  {(field) => (
                    <LabeledInput
                      label={t`Days to reach 100%`}
                      type="number"
                      step={1}
                      min={1}
                      value={field.state.value}
                      onChange={(event) =>
                        field.handleChange(event.target.value)
                      }
                      errors={field.state.meta.errors}
                    />
                  )}
                </form.Field>
              ) : (
                <form.Field name="percentage">
                  {(field) => (
                    <LabeledInput
                      label={t`Target percentage`}
                      type="number"
                      min={0}
                      max={100}
                      value={field.state.value}
                      onChange={(event) =>
                        field.handleChange(event.target.value)
                      }
                      errors={field.state.meta.errors}
                    />
                  )}
                </form.Field>
              )
            }
          </form.Subscribe>
          <RequestError error={set.error} />
          <Button type="submit" className="justify-self-end">
            {current ? t`Update rollout` : t`Start rollout`}
          </Button>
        </fieldset>
      </form>
      {current && (
        <div className="grid gap-2 border-t pt-3">
          <p className="text-sm text-muted-foreground">{t`A bump adds to the current percentage and ends any timed ramp.`}</p>
          <form
            className="flex flex-wrap items-end gap-2"
            noValidate
            onSubmit={(event) => {
              event.preventDefault()
              void bumpForm.handleSubmit()
            }}
          >
            <bumpForm.Field
              name="percentage"
              validators={{ onSubmit: bumpSchema }}
            >
              {(field) => (
                <LabeledInput
                  label={t`Percentage points to add`}
                  type="number"
                  min={0}
                  max={100}
                  value={field.state.value}
                  disabled={pending}
                  onChange={(event) => field.handleChange(event.target.value)}
                  errors={field.state.meta.errors}
                />
              )}
            </bumpForm.Field>
            <Button
              type="submit"
              variant="outline"
              disabled={pending}
            >{t`Bump percentage`}</Button>
            <RemoveRollout feature={feature} disabled={pending} />
          </form>
          <RequestError error={bump.error} />
        </div>
      )}
    </EditorDialog>
  )
}
