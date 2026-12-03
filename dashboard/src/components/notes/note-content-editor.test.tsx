// @vitest-environment jsdom
import { render } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { NoteContentEditor } from './note-content-editor'

vi.mock('@/components/telegram-editor/buttons-editor', () => ({
  ButtonsEditor: ({ buttons }: { buttons?: Array<{ text: string }> }) => (
    <div data-testid="buttons-editor">
      {buttons?.length ? `${buttons.length} buttons` : 'no buttons'}
    </div>
  ),
}))

describe('NoteContentEditor', () => {
  it('shows a sticker note warning while keeping buttons editable', () => {
    const view = render(
      <NoteContentEditor
        html=""
        setHtml={() => {}}
        buttons={[
          {
            id: '1',
            text: 'Open',
            type: 'btnurl',
            value: 'https://example.com',
            isSameRow: false,
            style: 'none',
          },
        ]}
        setButtons={() => {}}
        readOnly
      />,
    )

    expect(
      view.getByText('Sticker note can not have any text inside'),
    ).toBeTruthy()
    expect(view.getByTestId('buttons-editor').textContent).toContain(
      '1 buttons',
    )
    expect(view.queryByText('Write your message...')).toBeNull()
  })
})
