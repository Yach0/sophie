import { t } from 'ttag'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import type { components } from '@/lib/api-schema'
import { useLocale } from '@/shared/i18n'
import { NativeSelect } from './shared'

export type StoredAction = components['schemas']['StoredAction']
export type ActionOption = Pick<
  components['schemas']['FilterActionCatalogItem'],
  'name' | 'title' | 'data_schema' | 'default_data'
>

const objectValue = z.record(z.string(), z.unknown())
const fieldType = z.object({
  type: z.string().optional(),
  format: z.string().optional(),
  enum: z.array(z.string()).optional(),
  $ref: z.string().optional(),
})
const fieldSchema = fieldType.extend({
  title: z.string().optional(),
  default: z.unknown().optional(),
  anyOf: z.array(fieldType).optional(),
})
const actionSchema = z.object({
  properties: z.record(z.string(), fieldSchema).optional(),
  required: z.array(z.string()).optional(),
  $defs: z.record(z.string(), fieldType).optional(),
})

type FieldTypes = z.infer<typeof actionSchema>['$defs']
type FieldSchema = z.infer<typeof fieldSchema>

export interface ActionDraft {
  name: string
  data: Record<string, unknown>
  fields: Record<string, string>
}

function settings(action?: ActionOption) {
  const schema = actionSchema.safeParse(action?.data_schema)
  return schema.data
}

function fieldKind(field: FieldSchema, definitions: FieldTypes) {
  const type = field.anyOf?.find((choice) => choice.type !== 'null') ?? field
  const prefix = '#/$defs/'
  return type.$ref?.startsWith(prefix)
    ? (definitions?.[type.$ref.slice(prefix.length)] ?? type)
    : type
}

function usesJson(type: ReturnType<typeof fieldKind>) {
  return (
    !type.enum &&
    (!type.type || type.type === 'array' || type.type === 'object')
  )
}

function displayValue(
  value: unknown,
  type: ReturnType<typeof fieldKind>,
): string {
  if (value == null) return ''
  return usesJson(type) ? JSON.stringify(value, null, 2) : String(value)
}

export function toDraft(
  action: StoredAction,
  catalog: ReadonlyArray<ActionOption>,
): ActionDraft {
  const option = catalog.find(({ name }) => name === action.name)
  const data = action.data ?? option?.default_data ?? {}
  const schema = settings(option)
  const fields = Object.fromEntries(
    Object.entries(schema?.properties ?? {}).map(([name, field]) => [
      name,
      displayValue(
        Object.hasOwn(data, name) ? data[name] : field.default,
        fieldKind(field, schema?.$defs),
      ),
    ]),
  )
  return { name: action.name, data, fields }
}

function readValue(raw: string, kind: ReturnType<typeof fieldKind>): unknown {
  if (kind.format === 'duration') {
    // Pydantic accepts both seconds and ISO 8601 durations.
    const seconds = Number(raw)
    if (Number.isFinite(seconds)) return z.number().positive().parse(seconds)
    return z.iso.duration().parse(raw)
  }
  if (kind.enum) return z.enum(kind.enum).parse(raw)
  if (kind.type === 'string') return raw
  if (kind.type === 'integer') return z.int().parse(Number(raw))
  if (kind.type === 'number') return z.number().parse(Number(raw))
  if (kind.type === 'boolean')
    return z.enum(['true', 'false']).parse(raw) === 'true'
  const value: unknown = JSON.parse(raw)
  if (kind.type === 'array') return z.array(z.unknown()).parse(value)
  if (kind.type === 'object') return objectValue.parse(value)
  return value
}

export function actionPayload(
  draft: ActionDraft,
  catalog: ReadonlyArray<ActionOption>,
): { name: string; data: Record<string, unknown> } {
  const option = catalog.find(({ name }) => name === draft.name)
  const schema = settings(option)
  const data = { ...draft.data }
  for (const [name, field] of Object.entries(schema?.properties ?? {})) {
    const kind = fieldKind(field, schema?.$defs)
    const source = draft.fields[name] ?? ''
    const raw = source.trim()
    if (!raw) {
      if (field.anyOf?.some((choice) => choice.type === 'null'))
        data[name] = null
      else if (schema?.required?.includes(name))
        throw new Error(t`Complete all required action settings.`)
      else if (kind.type === 'string') data[name] = ''
      else delete data[name]
      continue
    }
    try {
      data[name] = readValue(
        kind.type === 'string' && !kind.format && !kind.enum ? source : raw,
        kind,
      )
    } catch (error) {
      if (!(error instanceof z.ZodError || error instanceof SyntaxError))
        throw error
      const label = fieldLabel(name, field, kind)
      throw new Error(t`Check the value for ${label}.`)
    }
  }
  return { name: draft.name, data }
}

function fieldLabel(
  name: string,
  field: FieldSchema,
  kind: ReturnType<typeof fieldKind>,
): string {
  if (kind.format === 'duration') return t`Duration`
  switch (name) {
    case 'notename':
      return t`Note name`
    case 'prompt':
      return t`Prompt`
    case 'reason':
      return t`Reason`
    case 'text':
      return t`Message text`
    case 'preview':
      return t`Link preview`
    case 'parse_mode':
      return t`Formatting`
    case 'file':
      return t`Attachment`
    case 'files':
      return t`Attachments`
    case 'buttons':
      return t`Message buttons`
    case 'rich_message':
      return t`Rich message`
    default:
      return field.title ?? name
  }
}

export function ActionFields({
  action,
  catalog,
  disabled,
  onChange,
}: {
  action: ActionDraft
  catalog: ReadonlyArray<ActionOption>
  disabled: boolean
  onChange: (value: ActionDraft) => void
}) {
  useLocale()
  const option = catalog.find(({ name }) => name === action.name)
  const schema = settings(option)

  return (
    <div className="grid gap-3">
      {Object.entries(schema?.properties ?? {})
        .filter(([name]) => name !== 'version')
        .map(([name, field]) => {
          const kind = fieldKind(field, schema?.$defs)
          const label = fieldLabel(name, field, kind)
          const value = action.fields[name] ?? ''
          const nullable = field.anyOf?.some((choice) => choice.type === 'null')
          const required = schema?.required?.includes(name) && !nullable
          const update = (next: string) =>
            onChange({ ...action, fields: { ...action.fields, [name]: next } })
          return (
            <label key={name} className="grid gap-1 text-sm">
              <span>
                {label}
                {required && <span aria-hidden> *</span>}
              </span>
              {kind.enum || kind.type === 'boolean' ? (
                <NativeSelect
                  value={value}
                  disabled={disabled}
                  onChange={(event) => update(event.target.value)}
                >
                  {(nullable || !value) && <option value="">{t`Unset`}</option>}
                  {kind.enum?.map((choice) => (
                    <option key={choice} value={choice}>
                      {choice}
                    </option>
                  ))}
                  {kind.type === 'boolean' && (
                    <>
                      <option value="true">{t`Yes`}</option>
                      <option value="false">{t`No`}</option>
                    </>
                  )}
                </NativeSelect>
              ) : kind.type === 'string' &&
                kind.format !== 'duration' &&
                (name === 'prompt' || name === 'text') ? (
                <Textarea
                  rows={2}
                  value={value}
                  disabled={disabled}
                  onChange={(event) => update(event.target.value)}
                />
              ) : usesJson(kind) ? (
                <>
                  <Textarea
                    rows={2}
                    value={value}
                    disabled={disabled}
                    onChange={(event) => update(event.target.value)}
                    className="font-mono"
                  />
                  <span className="text-muted-foreground">{t`JSON value`}</span>
                </>
              ) : (
                <>
                  <Input
                    value={value}
                    disabled={disabled}
                    type={
                      kind.type === 'integer' || kind.type === 'number'
                        ? 'number'
                        : 'text'
                    }
                    onChange={(event) => update(event.target.value)}
                  />
                  {kind.format === 'duration' && (
                    <span className="text-muted-foreground">{t`Enter seconds or an ISO 8601 duration. Leave blank for no time limit.`}</span>
                  )}
                </>
              )}
            </label>
          )
        })}
    </div>
  )
}

export function ActionBuilder({
  actions,
  catalog,
  maxActions,
  disabled,
  onChange,
}: {
  actions: Array<ActionDraft>
  catalog: ReadonlyArray<ActionOption>
  maxActions: number
  disabled: boolean
  onChange: (actions: Array<ActionDraft>) => void
}) {
  useLocale()
  const used = new Set(actions.map(({ name }) => name))
  const available = catalog.filter(({ name }) => !used.has(name))

  return (
    <div className="grid gap-2">
      {actions.map((action, index) => {
        const replace = (next: ActionDraft) =>
          onChange(
            actions.map((entry, position) =>
              position === index ? next : entry,
            ),
          )
        const choices = catalog.filter(
          ({ name }) => name === action.name || !used.has(name),
        )
        const number = index + 1
        return (
          <div
            className="grid gap-2 rounded-lg border p-3"
            key={action.name + ':' + index}
          >
            <div className="flex items-end gap-2">
              <label className="grid min-w-0 flex-1 gap-1 text-sm font-medium">
                {t`Action ${number}`}
                <NativeSelect
                  disabled={disabled}
                  value={action.name}
                  onChange={(event) =>
                    replace(toDraft({ name: event.target.value }, catalog))
                  }
                >
                  {!choices.some(({ name }) => name === action.name) && (
                    <option value={action.name}>{action.name}</option>
                  )}
                  {choices.map(({ name, title }) => (
                    <option key={name} value={name}>
                      {title}
                    </option>
                  ))}
                </NativeSelect>
              </label>
              <Button
                type="button"
                variant="outline"
                aria-label={t`Remove action ${number}`}
                disabled={disabled}
                onClick={() =>
                  onChange(actions.filter((_, position) => position !== index))
                }
              >{t`Remove`}</Button>
            </div>
            <ActionFields
              action={action}
              catalog={catalog}
              disabled={disabled}
              onChange={replace}
            />
          </div>
        )
      })}
      <Button
        className="w-fit"
        type="button"
        variant="outline"
        disabled={
          disabled || actions.length >= maxActions || available.length === 0
        }
        onClick={() => {
          const first = available[0]
          if (first)
            onChange([...actions, toDraft({ name: first.name }, catalog)])
        }}
      >{t`Add action`}</Button>
    </div>
  )
}

function durationOption(name: string): Partial<ActionOption> {
  const field =
    name === 'mute_user'
      ? 'mute_duration'
      : name === 'ban_user'
        ? 'ban_duration'
        : undefined
  return field
    ? {
        data_schema: {
          properties: {
            [field]: {
              anyOf: [{ type: 'string', format: 'duration' }, { type: 'null' }],
            },
          },
          required: [field],
        },
        default_data: { [field]: null },
      }
    : {}
}

export function simpleActionOption(
  action: components['schemas']['ActionInfo'],
): ActionOption {
  return { ...action, ...durationOption(action.name) }
}
