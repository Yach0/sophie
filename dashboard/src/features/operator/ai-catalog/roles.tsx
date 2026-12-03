import { useState } from 'react'
import { t } from 'ttag'
import { Button } from '@/components/ui/button'
import { useLocale } from '@/shared/i18n'
import { Choice, LabeledInput } from '../ui'
import { roleKey, rolesFor } from './catalog-forms'
import type { Meta, Role } from './catalog-forms'

type RoleSettings = Pick<Role, 'service_tier' | 'reasoning_effort' | 'priority'>

function RoleOptions({
  meta,
  settings,
  onChange,
}: {
  meta: Meta
  settings: RoleSettings
  onChange: (value: RoleSettings) => void
}) {
  useLocale()
  const defaultOption = { value: '', label: t`Default` }
  const tier = settings.service_tier ?? ''
  const effort = settings.reasoning_effort ?? ''
  return (
    <div className="grid gap-2 sm:grid-cols-3">
      <Choice
        label={t`Service tier`}
        value={tier}
        items={[
          defaultOption,
          ...new Set([...meta.service_tiers, tier].filter(Boolean)),
        ]}
        onChange={(value) =>
          onChange({ ...settings, service_tier: value || null })
        }
      />
      <Choice
        label={t`Reasoning effort`}
        value={effort}
        items={[
          defaultOption,
          ...new Set([...meta.reasoning_efforts, effort].filter(Boolean)),
        ]}
        onChange={(value) =>
          onChange({ ...settings, reasoning_effort: value || null })
        }
      />
      <LabeledInput
        label={t`Priority`}
        type="number"
        step={1}
        value={settings.priority ?? 0}
        onChange={(event) => {
          const priority = Number(event.target.value)
          if (Number.isSafeInteger(priority))
            onChange({ ...settings, priority })
        }}
      />
    </div>
  )
}

export function RoleEditor({
  meta,
  roles,
  onChange,
}: {
  meta: Meta
  roles: Array<Role>
  onChange: (value: Array<Role>) => void
}) {
  useLocale()
  const [mode, setMode] = useState(meta.modes[0] ?? '*')
  const [selectedPurpose, setPurpose] = useState('')
  const [settings, setSettings] = useState<RoleSettings>({ priority: 0 })
  const purposes = meta.purposes.filter(
    (purpose) => rolesFor(meta, mode, purpose).length,
  )
  const purpose = purposes.includes(selectedPurpose)
    ? selectedPurpose
    : (purposes[0] ?? '')
  const additions = rolesFor(meta, mode, purpose).filter(
    (role) => !roles.some((existing) => roleKey(role) === roleKey(existing)),
  )

  return (
    <fieldset className="grid gap-3 rounded-lg border p-3">
      <legend className="px-1 text-sm font-medium">{t`Role assignments`}</legend>
      <p className="text-sm text-muted-foreground">{t`Models assigned to the same mode and purpose run in priority order, lowest first.`}</p>
      {roles.map((role, index) => (
        <div
          key={roleKey(role)}
          className="grid gap-2 rounded-md bg-muted/50 p-2"
        >
          <div className="flex items-center justify-between gap-2">
            <code>{roleKey(role)}</code>
            <Button
              type="button"
              size="xs"
              variant="destructive"
              onClick={() =>
                onChange(roles.filter((_, position) => position !== index))
              }
            >{t`Remove role`}</Button>
          </div>
          <RoleOptions
            meta={meta}
            settings={role}
            onChange={(value) =>
              onChange(
                roles.map((item, position) =>
                  position === index ? { ...item, ...value } : item,
                ),
              )
            }
          />
        </div>
      ))}
      <div className="grid gap-2 sm:grid-cols-2">
        <Choice
          label={t`Mode`}
          value={mode}
          items={[
            { value: '*', label: t`All applicable modes` },
            ...meta.modes,
          ]}
          onChange={setMode}
        />
        <Choice
          label={t`Purpose`}
          value={purpose}
          items={purposes}
          onChange={setPurpose}
        />
      </div>
      <RoleOptions meta={meta} settings={settings} onChange={setSettings} />
      <Button
        className="justify-self-start"
        variant="outline"
        type="button"
        disabled={!additions.length}
        onClick={() =>
          onChange([
            ...roles,
            ...additions.map((role) => ({ ...role, ...settings })),
          ])
        }
      >{t`Add role`}</Button>
    </fieldset>
  )
}
