import { t } from 'ttag'
import { z } from 'zod'
import type { components } from '@/lib/api-schema'

type Schema = components['schemas']
export type Provider = Schema['ProviderResponse']
export type Model = Schema['ModelResponse']
export type Meta = Schema['CatalogMeta']
export type Role = Schema['AIModelRole']
export type UpstreamModel = Schema['OpenRouterModelInfo']

export const providerKinds = [
  'openrouter',
  'openai_compatible',
  'moderation',
] as const satisfies ReadonlyArray<Schema['AIProviderKind']>
const modes = [
  'disabled',
  'entertainment',
  'moderation',
  'support',
  'sophie_pm',
  'sophie_help',
] as const satisfies ReadonlyArray<Role['mode']>
const purposes = [
  'chatbot',
  'image_generation',
  'translation',
  'filters',
  'summary',
  'memory_writer',
  'moderation_reason',
  'sophie_inspect',
  'research',
  'transcription',
  'moderation',
] as const satisfies ReadonlyArray<Role['purpose']>

const roleSchema = z.object({
  mode: z.enum(modes),
  purpose: z.enum(purposes),
  service_tier: z.string().nullish(),
  reasoning_effort: z.string().nullish(),
  priority: z.int().optional(),
})

export function providerSchema() {
  return z.object({
    name: z
      .string()
      .trim()
      .min(1, t`Enter a provider name.`),
    kind: z.enum(providerKinds),
    base_url: z
      .string()
      .trim()
      .refine(
        (value) =>
          !value || z.url({ protocol: /^https?$/ }).safeParse(value).success,
        t`Enter an HTTP or HTTPS URL.`,
      ),
    api_key: z.string(),
    enabled: z.boolean(),
  })
}

export function providerUpdate(
  value: z.output<ReturnType<typeof providerSchema>>,
): Schema['ProviderUpdate'] {
  return {
    kind: value.kind,
    base_url: value.base_url || null,
    enabled: value.enabled,
    ...(value.api_key ? { api_key: value.api_key } : {}),
  }
}

export function roleKey(role: Role) {
  return role.mode + ':' + role.purpose
}

function isMode(mode: string): mode is Role['mode'] {
  return modes.some((value) => value === mode)
}

function isPurpose(purpose: string): purpose is Role['purpose'] {
  return purposes.some((value) => value === purpose)
}

export function rolesFor(
  meta: Meta,
  mode: string,
  purpose: string,
): Array<Role> {
  if (!isPurpose(purpose)) return []
  return (mode === '*' ? meta.modes : [mode])
    .filter(isMode)
    .filter((target) => meta.mode_purposes[target]?.includes(purpose))
    .map((target) => ({ mode: target, purpose, priority: 0 }))
}

export function modelSchema() {
  return z.object({
    name: z
      .string()
      .trim()
      .min(1, t`Enter a model name.`),
    provider: z.string().min(1, t`Select a provider.`),
    api_name: z.string().trim(),
    context_window_tokens: z
      .string()
      .refine(
        (value) =>
          !value || (Number.isSafeInteger(Number(value)) && Number(value) > 0),
        t`Enter a positive whole number of tokens.`,
      ),
    enabled: z.boolean(),
    supports_images: z.boolean(),
    supports_reasoning: z.boolean(),
    roles: z
      .array(roleSchema)
      .refine(
        (roles) => new Set(roles.map(roleKey)).size === roles.length,
        t`Assign each mode and purpose only once per model.`,
      ),
  })
}

export function catalogImportSchema() {
  const model = z.object({
    name: z.string().min(1),
    provider: z.string().min(1),
    api_name: z.string().nullish(),
    context_window_tokens: z.int().positive().nullish(),
    enabled: z.boolean().optional(),
    supports_images: z.boolean().optional(),
    supports_reasoning: z.boolean().optional(),
    roles: z.array(roleSchema).optional(),
    extra_params: z.record(z.string(), z.unknown()).nullish(),
  })
  return z.object({
    schema_version: z.literal(1).optional(),
    models: z
      .array(model)
      .refine(
        (models) =>
          new Set(models.map((item) => item.name)).size === models.length,
        t`Model names must be unique.`,
      ),
  })
}
