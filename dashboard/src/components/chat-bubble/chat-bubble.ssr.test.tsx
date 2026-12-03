// @vitest-environment node

import { renderToString } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { ChatBubble } from './index'

describe('ChatBubble on the server', () => {
  it('renders the bubble before browser HTML parsing is available', () => {
    const markup = renderToString(
      <ChatBubble content="<strong>Hello</strong>" timestamp="12:30" />,
    )

    expect(markup).toContain('12:30')
    expect(markup).not.toContain('<strong>Hello</strong>')
  })
})
