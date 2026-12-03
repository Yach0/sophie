import { describe, expect, it } from 'vitest'

import { htmlToTelegram, telegramToHtml } from '../conversion'

describe('htmlToTelegram', () => {
  it('preserves empty paragraphs as newlines', () => {
    const input = '<p>Hello</p><p></p><p>World</p>'
    expect(htmlToTelegram(input)).toBe('Hello\n\nWorld')
  })

  it('normalizes collapsible blockquotes', () => {
    const input =
      '<blockquote data-collapsible="true"><p>Quote</p></blockquote>'
    const result = htmlToTelegram(input)

    expect(result).toContain('<blockquote collapsible>')
    expect(result).toContain('Quote')
  })

  it('converts br tags to newlines without collapsing', () => {
    const input = '<p>Line 1</p><br/><br/><p>Line 2</p>'
    expect(htmlToTelegram(input)).toBe('Line 1\n\n\nLine 2')
  })

  it('preserves indentation', () => {
    const input = '<p>List:</p><p>  - Item 1</p><p>  - Item 2</p>'
    expect(htmlToTelegram(input)).toBe('List:\n  - Item 1\n  - Item 2')
  })

  it('preserves spoiler tags while normalizing paragraphs', () => {
    const input = '<p><tg-spoiler>Secret</tg-spoiler></p>'
    expect(htmlToTelegram(input)).toBe('<tg-spoiler>Secret</tg-spoiler>')
  })

  it('preserves custom emoji tags while normalizing paragraphs', () => {
    const input =
      '<p><tg-emoji emoji-id="5319159284896898649">😎</tg-emoji></p>'

    expect(htmlToTelegram(input)).toBe(
      '<tg-emoji emoji-id="5319159284896898649">😎</tg-emoji>',
    )
  })

  it('keeps links and code blocks intact', () => {
    const input =
      '<p><a href="https://example.com">link</a></p><pre><code class="language-js">const x = 1;</code></pre>'
    const result = htmlToTelegram(input)

    expect(result).toContain('<a href="https://example.com">link</a>')
    expect(result).toContain('<pre>')
    expect(result).toContain('<code class="language-js">const x = 1;</code>')
    expect(result).toContain('</pre>')
  })
})

describe('telegramToHtml', () => {
  it('wraps lines in paragraphs', () => {
    const input = 'Hello\nWorld'
    expect(telegramToHtml(input)).toBe('<p>Hello</p><p>World</p>')
  })

  it('preserves collapsible flag as data attribute', () => {
    const input = '<blockquote collapsible>Quote</blockquote>'
    expect(telegramToHtml(input)).toContain('data-collapsible="true"')
  })

  it('keeps additional blockquote attributes while setting collapsible', () => {
    const input = '<blockquote class="note" collapsible>Quote</blockquote>'
    const result = telegramToHtml(input)

    expect(result).toContain('data-collapsible="true"')
    expect(result).toContain('class="note"')
  })

  it('keeps custom emoji tags when converting to html paragraphs', () => {
    const input = '<tg-emoji emoji-id="5319159284896898649">😎</tg-emoji>'

    expect(telegramToHtml(input)).toBe(
      '<p><tg-emoji emoji-id="5319159284896898649">😎</tg-emoji></p>',
    )
  })
})
