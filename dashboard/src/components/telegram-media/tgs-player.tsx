import * as pako from 'pako'
import * as React from 'react'
import type lottieApi from 'lottie-web'
import { t } from 'ttag'
import { fetchMediaAsset } from '@/shared/api/media'
import { useLocale } from '@/shared/i18n'
import { cn } from '@/lib/utils'

type AnimationItem = {
  destroy: () => void
}

const tgsPayloadCache = new Map<string, Promise<string>>()
let lottieLoader: Promise<typeof lottieApi> | null = null

function loadLottie() {
  lottieLoader ??= import('lottie-web').then((module) => module.default)
  return lottieLoader
}

function decodeTgsPayload(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer)

  try {
    return new TextDecoder().decode(pako.ungzip(bytes))
  } catch {
    return new TextDecoder().decode(bytes)
  }
}

function loadTgsPayload(assetUrl: string): Promise<string> {
  const cached = tgsPayloadCache.get(assetUrl)
  if (cached) {
    return cached
  }

  const promise = (async () => {
    const response = await fetchMediaAsset(assetUrl)

    if (!response.ok) {
      throw new Error(`Failed to load TGS asset: ${response.status}`)
    }

    const buffer = await response.arrayBuffer()
    return decodeTgsPayload(buffer)
  })()

  tgsPayloadCache.set(assetUrl, promise)
  void promise.catch(() => tgsPayloadCache.delete(assetUrl))
  return promise
}

interface TelegramTgsPlayerProps {
  assetUrl: string
  className?: string
  title?: string
  /** When false, the lottie animation is destroyed to save CPU/memory.
   *  When true (default), the animation loads and plays. The tgsPayloadCache
   *  ensures the asset isn't re-downloaded when re-activating. */
  active?: boolean
  /** Called when the lottie animation is ready to play. */
  onLoaded?: () => void
}

export function TelegramTgsPlayer({
  assetUrl,
  className,
  title,
  active = true,
  onLoaded,
}: TelegramTgsPlayerProps) {
  useLocale()
  const containerRef = React.useRef<HTMLDivElement>(null)
  const [status, dispatchStatus] = React.useReducer(
    (_: 'idle' | 'loaded' | 'failed', next: 'idle' | 'loaded' | 'failed') =>
      next,
    'idle',
  )
  const onLoadedRef = React.useRef(onLoaded)

  React.useEffect(() => {
    onLoadedRef.current = onLoaded
  }, [onLoaded])

  React.useEffect(() => {
    const container = containerRef.current

    if (!container || !active) {
      // When deactivated, clear the container and reset loaded state
      // so the skeleton reappears on re-activation.
      if (container) {
        container.innerHTML = ''
      }
      dispatchStatus('idle')
      return
    }

    dispatchStatus('idle')

    let cancelled = false
    let animation: AnimationItem | null = null

    async function loadAnimation() {
      try {
        const [lottie, json] = await Promise.all([
          loadLottie(),
          loadTgsPayload(assetUrl),
        ])
        const animationData = JSON.parse(json)

        if (cancelled) return

        animation = lottie.loadAnimation({
          container: container as Element,
          renderer: 'svg',
          loop: true,
          autoplay: true,
          animationData,
          rendererSettings: {
            preserveAspectRatio: 'xMidYMid meet',
          },
        })
      } catch (_error) {
        if (!cancelled) {
          dispatchStatus('failed')
        }
        return
      }

      dispatchStatus('loaded')
      const handleLoaded = onLoadedRef.current
      if (handleLoaded) {
        handleLoaded()
      }
    }

    void loadAnimation()

    return () => {
      cancelled = true
      animation?.destroy()
    }
  }, [assetUrl, active])

  if (status === 'failed') {
    return (
      <span
        className={cn(
          'inline-flex items-center justify-center rounded-full bg-muted/70 text-[0.7em] text-muted-foreground',
          className,
        )}
        title={title}
      >
        {title || t`Sticker`}
      </span>
    )
  }

  return (
    <div className={cn('relative shrink-0', className)}>
      {status !== 'loaded' ? (
        <span className="absolute inset-0 animate-pulse rounded-lg bg-muted/70" />
      ) : null}
      <div
        ref={containerRef}
        className={cn('h-full w-full', status !== 'loaded' && 'opacity-0')}
      />
    </div>
  )
}
