import { useQueryClient } from '@tanstack/react-query'
import { t } from 'ttag'
import { z } from 'zod'
import type { components } from '@/lib/api-schema'
import { $api } from '@/shared/api/client'

export type Federation = components['schemas']['FederationDetailResponse']
export const federationsQuery = $api.queryOptions('get', '/v1/federations')

export function federationParams(fed_id: string) {
  return { path: { fed_id } }
}

export function useInvalidateFederation(fedId: string) {
  const client = useQueryClient()
  const params = federationParams(fedId)
  return async () => {
    await Promise.all([
      client.invalidateQueries({ queryKey: federationsQuery.queryKey }),
      ...[
        '/v1/federations/{fed_id}',
        '/v1/federations/{fed_id}/bans',
        '/v1/federations/{fed_id}/chats',
        '/v1/federations/{fed_id}/subscriptions',
      ].map((endpoint) =>
        client.invalidateQueries({ queryKey: ['get', endpoint, { params }] }),
      ),
    ])
  }
}

export function federationNameSchema() {
  return z
    .string()
    .trim()
    .min(1, t`Enter a federation name.`)
    .refine(
      (value) => [...value].length <= 60,
      t`Enter a name with at most 60 characters.`,
    )
}

export function chatObjectIdSchema() {
  return z
    .string()
    .trim()
    .regex(/^[0-9a-f]{24}$/, t`Enter the chat’s 24-character SophieHub ID.`)
}

export function banSchema() {
  return z.object({
    user_id: z
      .string()
      .trim()
      .refine(
        (value) =>
          /^\d+$/.test(value) &&
          Number.isSafeInteger(Number(value)) &&
          Number(value) > 0,
        t`Enter a valid Telegram user ID.`,
      )
      .transform(Number),
    reason: z
      .string()
      .trim()
      .transform((value) => value || null),
  })
}
