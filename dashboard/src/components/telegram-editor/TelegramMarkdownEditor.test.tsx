import { render, waitFor } from '@testing-library/react'
import { beforeAll, describe, expect, it } from 'vitest'
import { ensureDom } from './__tests__/test-dom'
import { TelegramMarkdownEditor } from './TelegramMarkdownEditor'

ensureDom()

if (typeof globalThis.HTMLElement === 'undefined') {
  globalThis.HTMLElement = window.HTMLElement
}

if (typeof globalThis.requestAnimationFrame !== 'function') {
  globalThis.requestAnimationFrame = (callback: FrameRequestCallback) =>
    window.setTimeout(callback, 0)
}

beforeAll(() => {
  if (typeof globalThis.getSelection !== 'function') {
    globalThis.getSelection = window.getSelection.bind(window)
  }
})

describe('TelegramMarkdownEditor', () => {
  it('hides the placeholder when default content is present', async () => {
    const view = render(
      <TelegramMarkdownEditor defaultValue="<p>Hello there</p>" />,
    )

    await waitFor(() => {
      expect(view.queryByText('Write your message...')).toBeNull()
    })
  })

  it('renders custom emoji nodes inside the editor', async () => {
    const view = render(
      <TelegramMarkdownEditor
        defaultValue={
          '<p><tg-emoji emoji-id="5319159284896898649">😎</tg-emoji></p>'
        }
      />,
    )

    await waitFor(() => {
      expect(view.getByRole('button', { name: 'Custom emoji 😎' })).toBeTruthy()
    })
  })

  it('keeps the original emoji accessible on the custom emoji trigger', async () => {
    const view = render(
      <TelegramMarkdownEditor
        defaultValue={
          '<p><tg-emoji emoji-id="5319159284896898649">😎</tg-emoji></p>'
        }
        resolvedMedia={{
          '5319159284896898649': {
            kind: 'custom_emoji',
            telegram_type: 'custom_emoji',
            custom_emoji_id: '5319159284896898649',
            file_id: 'file123',
            file_unique_id: 'unique123',
            emoji: '😎',
            width: 100,
            height: 100,
            is_animated: false,
            is_video: false,
            needs_repainting: false,
            format: 'webp',
          },
        }}
      />,
    )

    const trigger = await view.findByRole('button', { name: 'Custom emoji 😎' })

    expect(trigger.getAttribute('aria-label')).toBe('Custom emoji 😎')
  })
})
