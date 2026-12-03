import { isValidElement } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { BubbleContent } from './bubble-content'
import type { ReactElement, ReactNode } from 'react'

vi.mock('@/components/telegram-media/asset', () => ({
  TelegramMediaAsset: ({ title }: { title: string }) => <span>{title}</span>,
}))

function findElementByType(node: ReactNode, type: string): ReactElement | null {
  if (!isValidElement(node)) {
    return null
  }

  if (node.type === type) {
    return node
  }

  const children = (node as ReactElement<{ children?: ReactNode }>).props
    .children
  if (Array.isArray(children)) {
    for (const child of children) {
      const found = findElementByType(child, type)
      if (found) return found
    }
    return null
  }

  return findElementByType(children, type)
}

describe('BubbleContent', () => {
  it('renders live photos as visual media attachments', () => {
    const element = BubbleContent({
      processedContent: <span>caption</span>,
      handleContentClick: () => {},
      contentType: 'live_photo',
      mediaUrl: 'https://example.com/live-photo.jpg',
    })

    const image = findElementByType(element, 'img')

    const imageProps = image?.props as
      | { src?: string; alt?: string }
      | undefined

    expect(imageProps?.src).toBe('https://example.com/live-photo.jpg')
    expect(imageProps?.alt).toBe('Attachment')
  })
})
