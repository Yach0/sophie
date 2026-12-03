import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  apiButtonsToEditor,
  editorButtonsToApi,
  htmlToTelegram,
  telegramToHtml,
} from './conversion'

// Mock crypto.randomUUID
const mockUUID = 'mock-uuid-12345'
Object.defineProperty(global, 'crypto', {
  value: {
    randomUUID: () => mockUUID,
  },
})

describe('conversion', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('falls back when randomUUID is unavailable', () => {
    Object.defineProperty(global, 'crypto', {
      value: {
        getRandomValues: (buffer: Uint8Array) => {
          buffer.set([0, 1, 2, 3, 4, 5, 70, 7, 136, 9, 10, 11, 12, 13, 14, 15])
          return buffer
        },
      },
    })

    const result = apiButtonsToEditor([
      [{ text: 'Button 1', action: 'url', data: 'data1' }],
    ])

    expect(result[0]?.id).toBe('00010203-0405-4607-8809-0a0b0c0d0e0f')

    Object.defineProperty(global, 'crypto', {
      value: {
        randomUUID: () => mockUUID,
      },
    })
  })

  describe('htmlToTelegram', () => {
    it('should return empty string for null/undefined input', () => {
      expect(htmlToTelegram('')).toBe('')
      expect(htmlToTelegram(null as any)).toBe('')
      expect(htmlToTelegram(undefined as any)).toBe('')
    })

    it('should normalize paragraphs by removing p tags and replacing with newlines', () => {
      const html = '<p>First paragraph</p><p>Second paragraph</p>'
      const result = htmlToTelegram(html)
      expect(result).toBe('First paragraph\nSecond paragraph')
    })

    it('should normalize line breaks', () => {
      const html = '<p>Line 1<br>Line 2<br/>Line 3</p>'
      const result = htmlToTelegram(html)
      expect(result).toBe('Line 1\nLine 2\nLine 3')
    })

    it('should handle paragraph attributes', () => {
      const html = '<p class="test">Content</p>'
      const result = htmlToTelegram(html)
      expect(result).toBe('Content')
    })

    it('should normalize blockquotes correctly', () => {
      const html =
        '<blockquote data-collapsible="true">Quote content</blockquote>'
      const result = htmlToTelegram(html)
      expect(result).toBe('<blockquote collapsible>Quote content</blockquote>')
    })

    it('should handle blockquotes without collapsible attribute', () => {
      const html = '<blockquote class="quote">Normal quote</blockquote>'
      const result = htmlToTelegram(html)
      expect(result).toBe('<blockquote class="quote">Normal quote</blockquote>')
    })

    it('should collapse whitespace at start and end', () => {
      const html = '<p>  Content with spaces  </p>'
      const result = htmlToTelegram(html)
      expect(result).toBe('Content with spaces')
    })

    it('should handle multiple newlines', () => {
      const html = '<p>Content</p>\n\n\n<p>More content</p>'
      const result = htmlToTelegram(html)
      expect(result).toBe('Content\n\n\n\nMore content')
    })

    it('should handle complex HTML with mixed elements', () => {
      const html =
        '<p>Paragraph</p><blockquote data-collapsible="true">Quote</blockquote><p>Another paragraph</p>'
      const result = htmlToTelegram(html)
      expect(result).toBe(
        'Paragraph\n<blockquote collapsible>Quote</blockquote>Another paragraph',
      )
    })
  })

  describe('telegramToHtml', () => {
    it('should return empty string for null/undefined input', () => {
      expect(telegramToHtml('')).toBe('')
      expect(telegramToHtml(null as any)).toBe('')
      expect(telegramToHtml(undefined as any)).toBe('')
    })

    it('should convert plain text to paragraphs', () => {
      const telegram = 'Line 1\nLine 2\nLine 3'
      const result = telegramToHtml(telegram)
      expect(result).toBe('<p>Line 1</p><p>Line 2</p><p>Line 3</p>')
    })

    it('should handle empty lines', () => {
      const telegram = 'Line 1\n\nLine 3'
      const result = telegramToHtml(telegram)
      expect(result).toBe('<p>Line 1</p><p></p><p>Line 3</p>')
    })

    it('should preserve collapsible blockquotes', () => {
      const telegram = '<blockquote collapsible>Quote content</blockquote>'
      const result = telegramToHtml(telegram)
      expect(result).toBe(
        '<p><blockquote data-collapsible="true" >Quote content</blockquote></p>',
      )
    })

    it('should handle mixed content', () => {
      const telegram =
        'Regular text\n<blockquote collapsible>Quote</blockquote>\nMore text'
      const result = telegramToHtml(telegram)
      expect(result).toBe(
        '<p>Regular text</p><p><blockquote data-collapsible="true" >Quote</blockquote></p><p>More text</p>',
      )
    })

    it('should trim lines before wrapping in paragraphs', () => {
      const telegram = '  Trimmed line  \n  Another trimmed line  '
      const result = telegramToHtml(telegram)
      expect(result).toBe(
        '<p>  Trimmed line  </p><p>  Another trimmed line  </p>',
      )
    })
  })

  describe('apiButtonsToEditor', () => {
    it('should convert single row of buttons', () => {
      const apiButtons = [[{ text: 'Button 1', action: 'url', data: 'data1' }]]

      const result = apiButtonsToEditor(apiButtons as any)

      expect(result).toHaveLength(1)
      expect(result[0]).toEqual({
        id: mockUUID,
        text: 'Button 1',
        type: 'btnurl',
        value: 'data1',
        isSameRow: false,
        style: 'none',
      })
    })

    it('should convert multiple rows of buttons', () => {
      const apiButtons = [
        [{ text: 'Button 1', action: 'note', data: 'data1' }],
        [{ text: 'Button 2', action: 'url', data: 'https://example.com' }],
      ]

      const result = apiButtonsToEditor(apiButtons as any)

      expect(result).toHaveLength(2)
      expect(result[0]?.isSameRow).toBe(false)
      expect(result[1]?.isSameRow).toBe(false)
    })

    it('should handle multiple buttons in same row', () => {
      const apiButtons = [
        [
          { text: 'Button 1', action: 'note', data: 'data1' },
          { text: 'Button 2', action: 'note', data: 'data2' },
        ],
      ]

      const result = apiButtonsToEditor(apiButtons as any)

      expect(result).toHaveLength(2)
      expect(result[0]?.isSameRow).toBe(false)
      expect(result[1]?.isSameRow).toBe(true)
    })

    it('should handle complex data by stringifying it', () => {
      const complexData = { key: 'value', nested: { prop: true } }
      const apiButtons = [
        [{ text: 'Complex', action: 'note', data: complexData }],
      ]

      const result = apiButtonsToEditor(apiButtons as any)

      expect(result[0]?.value).toBe(JSON.stringify(complexData))
    })

    it('should handle empty array', () => {
      const result = apiButtonsToEditor([])
      expect(result).toHaveLength(0)
    })

    it('should handle empty rows', () => {
      const apiButtons = [
        [],
        [{ text: 'Button', action: 'note', data: 'data' }],
      ]

      const result = apiButtonsToEditor(apiButtons as any)

      expect(result).toHaveLength(1)
      expect(result[0]?.text).toBe('Button')
    })

    it('should preserve api button styles including default/null', () => {
      const apiButtons: Array<
        Array<{
          text: string
          action: string
          data: string
          style: 'primary' | 'success' | 'danger' | null
        }>
      > = [
        [{ text: 'Default', action: 'url', data: 'a', style: null }],
        [{ text: 'Success', action: 'url', data: 'b', style: 'success' }],
        [{ text: 'Danger', action: 'url', data: 'c', style: 'danger' }],
        [{ text: 'Primary', action: 'url', data: 'd', style: 'primary' }],
      ]

      const result = apiButtonsToEditor(apiButtons as any)

      expect(result[0]?.style).toBe('none')
      expect(result[1]?.style).toBe('success')
      expect(result[2]?.style).toBe('danger')
      expect(result[3]?.style).toBe('primary')
    })
  })

  describe('editorButtonsToApi', () => {
    it('should convert single button', () => {
      const editorButtons = [
        {
          id: 'btn1',
          text: 'Button 1',
          type: 'btnurl' as any,
          value: 'data1',
          isSameRow: false,
        },
      ]

      const result = editorButtonsToApi(editorButtons)

      expect(result).toHaveLength(1)
      expect(result[0]).toHaveLength(1)
      expect(result[0]?.[0]).toEqual({
        text: 'Button 1',
        action: 'url',
        data: 'data1',
        style: null,
      })
    })

    it('should group buttons in same row', () => {
      const editorButtons = [
        {
          id: 'btn1',
          text: 'Button 1',
          type: 'callback' as any,
          value: 'data1',
          isSameRow: false,
        },
        {
          id: 'btn2',
          text: 'Button 2',
          type: 'callback' as any,
          value: 'data2',
          isSameRow: true,
        },
      ]

      const result = editorButtonsToApi(editorButtons)

      expect(result).toHaveLength(1)
      expect(result[0]).toHaveLength(2)
      expect(result[0]?.[0]?.text).toBe('Button 1')
      expect(result[0]?.[1]?.text).toBe('Button 2')
    })

    it('should handle multiple rows', () => {
      const editorButtons = [
        {
          id: 'btn1',
          text: 'Button 1',
          type: 'callback' as any,
          value: 'data1',
          isSameRow: false,
        },
        {
          id: 'btn2',
          text: 'Button 2',
          type: 'url' as any,
          value: 'https://example.com',
          isSameRow: true,
        },
        {
          id: 'btn3',
          text: 'Button 3',
          type: 'callback' as any,
          value: 'data3',
          isSameRow: false,
        },
      ]

      const result = editorButtonsToApi(editorButtons)

      expect(result).toHaveLength(2)
      expect(result[0]).toHaveLength(2)
      expect(result[1]).toHaveLength(1)
    })

    it('should handle empty array', () => {
      const result = editorButtonsToApi([])
      expect(result).toHaveLength(0)
    })

    it('should serialize button styles back to api format', () => {
      const editorButtons = [
        {
          id: 'btn1',
          text: 'Default',
          type: 'btnurl' as any,
          value: 'data1',
          isSameRow: false,
          style: 'none' as const,
        },
        {
          id: 'btn2',
          text: 'Primary',
          type: 'btnurl' as any,
          value: 'data2',
          isSameRow: false,
          style: 'primary' as const,
        },
      ]

      const result = editorButtonsToApi(editorButtons)

      expect(result[0]?.[0]?.style).toBeNull()
      expect(result[1]?.[0]?.style).toBe('primary')
    })
  })

  describe('roundtrip button conversion', () => {
    it('should preserve button structure through roundtrip', () => {
      const originalApiButtons = [
        [
          { text: 'Button 1', action: 'note', data: 'data1', style: null },
          {
            text: 'Button 2',
            action: 'url',
            data: 'https://example.com',
            style: null,
          },
        ],
        [{ text: 'Button 3', action: 'note', data: 'data3', style: null }],
      ]

      const editorButtons = apiButtonsToEditor(originalApiButtons as any)
      const backToApiButtons = editorButtonsToApi(editorButtons)

      expect(backToApiButtons).toEqual(originalApiButtons)
    })
  })
})
