import { render } from '@testing-library/react'
import { renderToString } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import { useChatContent } from './hooks'

function RichMessage() {
  const { processedContent } = useChatContent(
    '<strong>Hello</strong><script>unexpected</script>',
  )
  return <div>{processedContent}</div>
}

describe('useChatContent hydration', () => {
  it('renders sanitized formatting after the server markup hydrates', async () => {
    const markup = renderToString(<RichMessage />)
    expect(markup).toBe('<div></div>')

    const container = document.createElement('div')
    container.innerHTML = markup
    const onRecoverableError = vi.fn()
    const { findByText, unmount } = render(<RichMessage />, {
      container,
      hydrate: true,
      onRecoverableError,
    })

    try {
      expect((await findByText('Hello')).tagName).toBe('STRONG')
      expect(container.querySelector('script')).toBeNull()
      expect(onRecoverableError).not.toHaveBeenCalled()
    } finally {
      unmount()
    }
  })
})
