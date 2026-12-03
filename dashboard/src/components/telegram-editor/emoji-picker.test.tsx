// @vitest-environment jsdom
import { render, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ensureDom } from './__tests__/test-dom'
import { EmojiPicker } from './emoji-picker'
import type * as React from 'react'

ensureDom()

vi.mock('frimousse', () => ({
  EmojiPicker: {
    Root: ({ children }: { children: React.ReactNode }) => (
      <div>{children}</div>
    ),
    Search: (props: React.InputHTMLAttributes<HTMLInputElement>) => (
      <input {...props} />
    ),
    Viewport: ({ children }: { children: React.ReactNode }) => (
      <div>{children}</div>
    ),
    Loading: ({ children }: { children: React.ReactNode }) => (
      <div>{children}</div>
    ),
    Empty: ({ children }: { children: React.ReactNode }) => (
      <div>{children}</div>
    ),
    List: () => <div>Normal emoji list</div>,
  },
}))

const useQueryMock = vi.fn()

vi.mock('@tanstack/react-query', () => ({
  useQuery: (...args: Array<unknown>) => useQueryMock(...args),
}))

vi.mock('motion/react', () => ({
  useInView: () => true,
}))

vi.mock('@/lib/auth-token', () => ({
  getAuthToken: () => null,
}))

vi.mock('@/components/telegram-media/asset', () => ({
  TelegramMediaAsset: ({ title }: { title?: string }) => <span>{title}</span>,
}))

describe('EmojiPicker', () => {
  beforeEach(() => {
    useQueryMock.mockReset()
  })

  it('shows animated emoji from the selected predefined set', async () => {
    const user = userEvent.setup()

    useQueryMock.mockImplementation((options: { queryKey: Array<string> }) => ({
      data: {
        title: options.queryKey[1],
        stickers: [
          {
            kind: 'custom_emoji',
            telegram_type: 'custom_emoji',
            custom_emoji_id: `${options.queryKey[1]}-id`,
            file_id: 'file-1',
            file_unique_id: `${options.queryKey[1]}-unique`,
            emoji: options.queryKey[1] === 'RestrictedEmoji' ? 'Alpha' : 'Beta',
            width: 100,
            height: 100,
            is_animated: true,
            is_video: false,
            needs_repainting: false,
            format: 'tgs',
            asset_url: 'https://example.com/emoji.tgs',
          },
        ],
      },
      isLoading: false,
      error: null,
    }))

    const view = render(<EmojiPicker onEmojiSelect={() => {}} />)
    const picker = within(view.container)

    await user.click(picker.getByRole('button', { name: 'Animated' }))

    expect(picker.getByRole('button', { name: 'RestrictedEmoji' })).toBeTruthy()
    expect(picker.getByRole('button', { name: 'NewsEmoji' })).toBeTruthy()
    expect(picker.getByText('Alpha')).toBeTruthy()

    await user.click(picker.getByRole('button', { name: 'NewsEmoji' }))

    expect(picker.getByText('Beta')).toBeTruthy()
  })

  it('calls onCustomEmojiSelect when an animated emoji is clicked', async () => {
    const user = userEvent.setup()
    const onCustomEmojiSelect = vi.fn()

    useQueryMock.mockReturnValue({
      data: {
        title: 'RestrictedEmoji',
        stickers: [
          {
            kind: 'custom_emoji',
            telegram_type: 'custom_emoji',
            custom_emoji_id: 'animated-id',
            file_id: 'file-1',
            file_unique_id: 'unique-1',
            emoji: 'Wave',
            width: 100,
            height: 100,
            is_animated: true,
            is_video: false,
            needs_repainting: false,
            format: 'tgs',
            asset_url: 'https://example.com/emoji.tgs',
          },
        ],
      },
      isLoading: false,
      error: null,
    })

    const view = render(
      <EmojiPicker
        onEmojiSelect={() => {}}
        onCustomEmojiSelect={onCustomEmojiSelect}
      />,
    )
    const picker = within(view.container)

    await user.click(picker.getByRole('button', { name: 'Animated' }))
    await user.click(picker.getByRole('button', { name: 'Wave' }))

    expect(onCustomEmojiSelect).toHaveBeenCalledWith(
      expect.objectContaining({
        custom_emoji_id: 'animated-id',
        emoji: 'Wave',
      }),
    )
  })
})
