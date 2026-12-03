import { useHydrated } from '@tanstack/react-router'
import DOMPurify from 'dompurify'
import * as React from 'react'
import type { ResolvedTelegramMediaMap } from '@/lib/telegram-media'
import { TelegramMediaAsset } from '@/components/telegram-media/asset'

interface BubbleGeometryProps {
  isUser?: boolean
  stackMode?: 'first' | 'middle' | 'last' | 'single'
  showTail?: boolean
}

export function useBubbleGeometry({
  isUser,
  stackMode,
  showTail,
}: BubbleGeometryProps) {
  const containerRef = React.useRef<HTMLDivElement>(null)
  const [dimensions, setDimensions] = React.useState({ width: 0, height: 0 })

  React.useLayoutEffect(() => {
    if (!containerRef.current) return

    const measure = () => {
      const container = containerRef.current
      if (!container) return
      const { offsetWidth, offsetHeight } = container
      setDimensions({ width: offsetWidth, height: offsetHeight })
    }

    measure()

    const observer = new ResizeObserver(() => {
      measure()
    })

    observer.observe(containerRef.current)
    return () => observer.disconnect()
  }, [])

  const bubblePath = React.useMemo(() => {
    const { width, height } = dimensions
    if (width === 0 || height === 0) return ''

    const r2xl = 16
    const rSm = 2

    // Determine radii based on stackMode and isUser
    const radii = { tl: r2xl, tr: r2xl, br: r2xl, bl: r2xl }

    if (isUser) {
      if (stackMode === 'single') radii.br = 0
      else if (stackMode === 'first') radii.br = rSm
      else if (stackMode === 'middle') {
        radii.tr = rSm
        radii.br = rSm
      } else if (stackMode === 'last') {
        radii.tr = rSm
        radii.br = 0
      }
    } else {
      if (stackMode === 'single') radii.bl = 0
      else if (stackMode === 'first') radii.bl = rSm
      else if (stackMode === 'middle') {
        radii.tl = rSm
        radii.bl = rSm
      } else if (stackMode === 'last') {
        radii.tl = rSm
        radii.bl = 0
      }
    }

    // Tail configuration
    // _tailWidth = 10, _tailHeight = 10 are unused but kept for reference if needed

    let d = `M ${radii.tl} 0`

    // Top Line
    d += ` H ${width - radii.tr}`

    // Top-Right Corner
    if (radii.tr > 0) {
      d += ` A ${radii.tr} ${radii.tr} 0 0 1 ${width} ${radii.tr}`
    } else {
      d += ` L ${width} 0`
    }

    // Right Side & Tail
    if (isUser && showTail) {
      // Stop before bottom for tail
      d += ` V ${height - 14}`
      // Tail
      d += ` C ${width} ${height - 5}, ${width + 10} ${height}, ${width + 10} ${height}`
      d += ` C ${width + 6} ${height}, ${width} ${height}, ${width - 6} ${height}`
    } else {
      // Standard right side
      d += ` V ${height - radii.br}`
      if (radii.br > 0)
        d += ` A ${radii.br} ${radii.br} 0 0 1 ${width - radii.br} ${height}`
      else d += ` L ${width} ${height}`
    }

    // Bottom Line & Left Tail
    if (!isUser && showTail) {
      // Line to left side (stop before tail)
      d += ` L 6 ${height}`
      // Left Tail
      d += ` C 0 ${height}, -10 ${height}, -10 ${height}` // Tip
      d += ` C -10 ${height}, 0 ${height - 5}, 0 ${height - 14}` // Back to side
    } else {
      d += ` L ${radii.bl} ${height}`
      if (radii.bl > 0)
        d += ` A ${radii.bl} ${radii.bl} 0 0 1 0 ${height - radii.bl}`
      else d += ` L 0 ${height}`
    }

    // Left Side
    d += ` V ${radii.tl}`
    if (radii.tl > 0) d += ` A ${radii.tl} ${radii.tl} 0 0 1 ${radii.tl} 0`

    d += ` Z`
    return d
  }, [dimensions, isUser, stackMode, showTail])

  return { containerRef, bubblePath, dimensions }
}

function preprocessChatHtml(content: string): string {
  let html = content

  html = html.replace(
    /<blockquote\b([^>]*)>([\s\S]*?)<\/blockquote>/g,
    (match, attrs, body) => {
      if (attrs.includes('collapsible')) {
        const toggle = '<div class="quote-toggle" aria-hidden="true">⌄</div>'
        return `<blockquote${attrs}>${body}${toggle}</blockquote>`
      }

      return match
    },
  )

  html = html.replace(
    /<pre\b([^>]*)>([\s\S]*?)<\/pre>/g,
    (_match, preAttrs, preBody) => {
      let lang = 'code'
      let codeHtml: string

      const codeMatch = preBody.match(/<code\b([^>]*)>([\s\S]*?)<\/code>/)

      if (codeMatch) {
        const codeAttrs = codeMatch[1]
        const codeInner = codeMatch[2]
        const langMatch = codeAttrs.match(/(?:language|lang)-(\w+)/)

        if (langMatch) lang = langMatch[1]

        codeHtml = `<code${codeAttrs}>${codeInner}</code>`
      } else {
        codeHtml = `<code>${preBody}</code>`
      }

      const header = `<div class="code-header"><span class="code-lang">${lang}</span><button class="code-copy" type="button">Copy</button></div>`

      return `<pre${preAttrs}>${header}<div class="code-content">${codeHtml}</div></pre>`
    },
  )

  return html
}

function toReactAttributeName(attributeName: string) {
  if (attributeName === 'class') return 'className'
  if (attributeName === 'for') return 'htmlFor'
  if (attributeName.startsWith('data-') || attributeName.startsWith('aria-')) {
    return attributeName
  }

  return attributeName.replace(/-([a-z])/g, (_match, letter: string) =>
    letter.toUpperCase(),
  )
}

function renderNode(
  node: ChildNode,
  key: string,
  resolvedMedia: ResolvedTelegramMediaMap,
): React.ReactNode {
  if (node.nodeType === Node.TEXT_NODE) {
    return node.textContent
  }

  if (node.nodeType !== Node.ELEMENT_NODE) {
    return null
  }

  const element = node as HTMLElement
  const tagName = element.tagName.toLowerCase()

  if (tagName === 'tg-emoji') {
    const emojiId =
      element.getAttribute('emoji-id') || element.getAttribute('emoji_id') || ''
    const fallback = element.textContent.trim()
    const media = resolvedMedia[emojiId]

    if (!media) {
      return fallback || null
    }

    return React.createElement(TelegramMediaAsset, {
      key,
      media,
      inline: true,
      title: fallback || media.emoji || 'Custom emoji',
    })
  }

  const props: Record<string, unknown> = { key }

  for (const attribute of element.getAttributeNames()) {
    const reactAttributeName = toReactAttributeName(attribute)
    const value = element.getAttribute(attribute)

    if (value !== null) {
      props[reactAttributeName] = value
    }
  }

  const children = Array.from(element.childNodes).map((child, index) =>
    renderNode(child, `${key}-${index}`, resolvedMedia),
  )

  return React.createElement(tagName, props, ...children)
}

export function useChatContent(
  content?: string,
  resolvedMedia: ResolvedTelegramMediaMap = {},
) {
  const hydrated = useHydrated()
  const processedContent = React.useMemo(() => {
    if (!hydrated || !content) return ''

    const sanitizedHtml = DOMPurify.sanitize(preprocessChatHtml(content), {
      ADD_TAGS: ['tg-spoiler', 'tg-emoji'],
      ADD_ATTR: ['emoji-id', 'emoji_id', 'collapsible', 'aria-hidden'],
    })

    const parser = new DOMParser()
    const document = parser.parseFromString(sanitizedHtml, 'text/html')

    return Array.from(document.body.childNodes).map((node, index) =>
      renderNode(node, `chat-node-${index}`, resolvedMedia),
    )
  }, [content, hydrated, resolvedMedia])

  const handleContentClick = React.useCallback(
    (e: React.MouseEvent<HTMLElement> | React.KeyboardEvent<HTMLElement>) => {
      const target = e.target as HTMLElement

      // 1. Spoilers
      const spoiler = target.closest('tg-spoiler')
      if (spoiler) {
        spoiler.classList.add('revealed')
      }

      // 2. Blockquotes
      const bq = target.closest('blockquote[collapsible]')
      if (bq && !target.closest('a')) {
        e.preventDefault()
        bq.classList.toggle('collapsed')
      }

      // 3. Copy Button
      const copyBtn = target.closest('.code-copy')
      if (copyBtn) {
        const pre = copyBtn.closest('pre')
        if (pre) {
          const code = pre.querySelector('code')
          const text = code?.textContent || pre.textContent || ''
          navigator.clipboard
            .writeText(text)
            .then(() => {
              const originalText = copyBtn.textContent
              copyBtn.textContent = 'Copied'
              setTimeout(() => {
                copyBtn.textContent = originalText
              }, 1500)
            })
            .catch((err) => console.error('Failed to copy code:', err))
        }
      }
    },
    [],
  )

  return { processedContent, handleContentClick }
}
