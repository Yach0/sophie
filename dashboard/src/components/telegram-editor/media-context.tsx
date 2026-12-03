import * as React from 'react'
import type {
  ResolvedTelegramMedia,
  ResolvedTelegramMediaMap,
} from '@/lib/telegram-media'

interface TelegramEditorMediaContextValue {
  media: ResolvedTelegramMediaMap
  addMedia: (emojiId: string, entry: ResolvedTelegramMedia) => void
  /** Sentinel that indicates a provider is mounted in the tree. */
  _provided: boolean
}

const TelegramEditorMediaContext =
  React.createContext<TelegramEditorMediaContextValue>({
    media: {},
    addMedia: () => {},
    _provided: false,
  })

export function TelegramEditorMediaProvider({
  children,
  resolvedMedia,
}: {
  children: React.ReactNode
  resolvedMedia?: ResolvedTelegramMediaMap | null
}) {
  const [dynamicMedia, setDynamicMedia] =
    React.useState<ResolvedTelegramMediaMap>({})

  const addMedia = React.useCallback(
    (emojiId: string, entry: ResolvedTelegramMedia) => {
      setDynamicMedia((prev) => ({ ...prev, [emojiId]: entry }))
    },
    [],
  )

  const merged = React.useMemo(
    () => ({ ...(resolvedMedia ?? {}), ...dynamicMedia }),
    [resolvedMedia, dynamicMedia],
  )

  const value = React.useMemo(
    () => ({ media: merged, addMedia, _provided: true }),
    [merged, addMedia],
  )

  return (
    <TelegramEditorMediaContext.Provider value={value}>
      {children}
    </TelegramEditorMediaContext.Provider>
  )
}

export function useTelegramEditorMedia() {
  return React.useContext(TelegramEditorMediaContext).media
}

export function useAddTelegramEditorMedia() {
  return React.useContext(TelegramEditorMediaContext).addMedia
}

/** Returns true if a TelegramEditorMediaProvider exists above in the tree. */
export function useHasTelegramEditorMediaProvider() {
  return React.useContext(TelegramEditorMediaContext)._provided
}
