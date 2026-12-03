import { z } from 'zod'
import type { WidgetLoginData } from './api'

const integer = z
  .union([z.number(), z.string().regex(/^\d+$/).transform(Number)])
  .pipe(z.int().positive())
const telegramFields = z.object({
  id: integer,
  auth_date: integer,
  first_name: z.string().min(1),
  hash: z.string().regex(/^[a-f0-9]{64}$/i),
  last_name: z.string().optional(),
  username: z.string().optional(),
  photo_url: z.string().optional(),
})

export function readWidgetLogin(
  search: Record<string, unknown>,
): WidgetLoginData | undefined {
  return telegramFields.safeParse(search).data
}
