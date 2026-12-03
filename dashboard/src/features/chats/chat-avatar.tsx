import type { ChatResponse } from './api'
import { resolveMediaUrl } from '@/shared/api/media'

export function Avatar({
  name,
  photo,
}: {
  name: string
  photo?: string | null
}) {
  const src = resolveMediaUrl(photo)
  return (
    <span
      aria-hidden="true"
      className="grid size-9 shrink-0 place-items-center overflow-hidden rounded-full bg-primary/10 text-sm font-semibold text-primary"
    >
      {src ? (
        <img src={src} alt="" className="size-full object-cover" />
      ) : (
        name.trim().charAt(0).toUpperCase()
      )}
    </span>
  )
}

export function ChatAvatar({
  chat,
}: {
  chat: Pick<ChatResponse, 'title' | 'photo_url'>
}) {
  return <Avatar name={chat.title} photo={chat.photo_url} />
}
