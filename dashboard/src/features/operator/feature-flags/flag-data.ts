import { useQueryClient } from '@tanstack/react-query'
import { t } from 'ttag'
import { z } from 'zod'
import type { components } from '@/lib/api-schema'
import { $api } from '@/shared/api/client'

type Schema = components['schemas']
export type Flag = Schema['FeatureFlag']
export type FlagValue = Schema['FeatureFlagUpdate']['value']
export type Rollout = Schema['RolloutInfo']
export type FeatureRole = Schema['FeatureRole']
export type ChatOverride = Schema['ChatOverride']
export const featureRoles = [
  'beta',
  'stable',
] as const satisfies ReadonlyArray<FeatureRole>

export const flagsQuery = $api.queryOptions('get', '/v1/operator/feature-flags')
export const rolloutsQuery = $api.queryOptions(
  'get',
  '/v1/operator/feature-flags/rollouts',
)
export const roleOverridesQuery = $api.queryOptions(
  'get',
  '/v1/operator/feature-flags/role-overrides',
)
export const chatOverridesPath = '/v1/operator/feature-flags/chat-overrides'

export function useInvalidateFlags() {
  const client = useQueryClient()
  return () =>
    client.invalidateQueries({
      predicate: ({ queryKey }) =>
        queryKey[0] === 'get' &&
        typeof queryKey[1] === 'string' &&
        (queryKey[1] === '/v1/operator/feature-flags' ||
          queryKey[1].startsWith('/v1/operator/feature-flags/')),
    })
}

export function flagValueSchema(flag?: Flag) {
  return z.string().transform((draft, context): FlagValue => {
    if (!flag) {
      context.addIssue({ code: 'custom', message: t`Select a flag.` })
      return z.NEVER
    }
    if (typeof flag.default === 'boolean') {
      if (draft === 'true' || draft === 'false') return draft === 'true'
      context.addIssue({ code: 'custom', message: t`Choose on or off.` })
      return z.NEVER
    }
    if (typeof flag.default === 'number') {
      const value = Number(draft)
      if (draft.trim() && Number.isFinite(value)) return value
      context.addIssue({ code: 'custom', message: t`Enter a valid number.` })
      return z.NEVER
    }
    if (flag.allowed_values?.includes(draft) || !flag.allowed_values)
      return draft
    context.addIssue({ code: 'custom', message: t`Choose an allowed value.` })
    return z.NEVER
  })
}

export function describeValue(value: FlagValue) {
  return value === true
    ? t`On`
    : value === false
      ? t`Off`
      : String(value) || t`Empty`
}

export function chatIdSchema() {
  return z
    .string()
    .trim()
    .refine(
      (value) =>
        /^-?\d+$/.test(value) &&
        Number.isSafeInteger(Number(value)) &&
        Number(value) !== 0,
      t`Enter a valid Telegram chat ID.`,
    )
    .transform(Number)
}

export function percentageSchema() {
  return z
    .string()
    .trim()
    .refine(
      (value) => /^\d+$/.test(value) && Number(value) <= 100,
      t`Enter a whole percentage from 0 to 100.`,
    )
    .transform(Number)
}

export function rolloutSchema(flag: Flag) {
  const value = flagValueSchema(flag)
  return z.discriminatedUnion('type', [
    z.object({
      type: z.literal('instant'),
      value,
      percentage: percentageSchema(),
      days: z.string(),
    }),
    z.object({
      type: z.literal('timed'),
      value,
      days: z
        .string()
        .trim()
        .refine(
          (days) =>
            /^\d+$/.test(days) &&
            Number.isSafeInteger(Number(days)) &&
            Number(days) > 0,
          t`Enter a positive whole number of days.`,
        )
        .transform(Number),
      percentage: z.string(),
    }),
  ])
}
