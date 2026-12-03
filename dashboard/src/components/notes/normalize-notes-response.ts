import type {
  NoteResponse,
  NoteWithResolvedMedia,
  ResolvedTelegramMediaMap,
} from '@/lib/telegram-media'

type NotesApiResponse =
  | Array<NoteResponse>
  | {
      notes?: Array<NoteResponse>
      resolved_media?: ResolvedTelegramMediaMap | null
    }
  | null
  | undefined

export function normalizeNotesResponse(
  response: NotesApiResponse,
): Array<NoteWithResolvedMedia> {
  if (!response) {
    return []
  }

  if (Array.isArray(response)) {
    return response
  }

  const sharedResolvedMedia = response.resolved_media ?? {}

  return (response.notes ?? []).map((note) => ({
    ...(note as unknown as NoteWithResolvedMedia),
    resolved_media:
      (note as unknown as NoteWithResolvedMedia).resolved_media ??
      sharedResolvedMedia,
  }))
}
