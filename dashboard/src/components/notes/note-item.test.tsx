// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from 'vitest'

// Mock dependencies
vi.mock('@tanstack/react-query', () => ({
  useIsFetching: vi.fn(() => 0),
}))

vi.mock('@/lib/api', () => ({
  $api: {
    queryOptions: vi.fn(() => ({ queryKey: ['test-query'] })),
  },
}))

vi.mock('@/lib/utils', () => ({
  cn: (...args: Array<unknown>) => args.flat().filter(Boolean).join(' '),
}))

describe('NoteItem', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('should import and render correctly', async () => {
    // Import after mocking
    const { NoteItem } = await import('./note-item')

    const mockNote = {
      id: 'note123',
      names: ['Test Note'],
      description: 'Test description',
      text: '<p>Test content</p>',
      file: null,
      buttons: [],
      parse_mode: 'html' as const,
      preview: null,
      created_date: '2024-01-01',
      edited_date: null,
      ai_description: false,
      note_group: null,
    }

    const defaultProps = {
      note: mockNote,
      selectedChatId: 'chat123',
      activeNoteId: undefined,
      isFirstItem: false,
      isLastItem: false,
      isSingleItem: false,
      onStartEdit: vi.fn(),
    }

    expect(() => {
      const element = NoteItem(defaultProps)
      expect(element).toBeDefined()
    }).not.toThrow()
  })

  it('should handle different note states', async () => {
    const { NoteItem } = await import('./note-item')

    const mockNote = {
      id: 'note456',
      names: ['Another Note'],
      description: null,
      text: null,
      file: null,
      buttons: [],
      parse_mode: 'html' as const,
      preview: null,
      created_date: '2024-01-01',
      edited_date: null,
      ai_description: false,
      note_group: null,
    }

    const props = {
      note: mockNote,
      selectedChatId: 'chat789',
      activeNoteId: 'note456',
      isFirstItem: true,
      isLastItem: false,
      isSingleItem: false,
      onStartEdit: vi.fn(),
    }

    expect(() => {
      const element = NoteItem(props)
      expect(element).toBeDefined()
    }).not.toThrow()
  })

  it('should handle sidebar mode', async () => {
    const { NoteItem } = await import('./note-item')

    const mockNote = {
      id: 'sidebar-note',
      names: ['Sidebar Note'],
      description: 'Sidebar description',
      text: 'Sidebar text',
      file: null,
      buttons: [],
      parse_mode: 'md' as const,
      preview: null,
      created_date: '2024-01-01',
      edited_date: null,
      ai_description: false,
      note_group: null,
    }

    const props = {
      note: mockNote,
      selectedChatId: 'chat-sidebar',
      activeNoteId: undefined,
      isFirstItem: false,
      isLastItem: false,
      isSingleItem: false,
      onStartEdit: vi.fn(),
      isSidebar: true,
    }

    expect(() => {
      const element = NoteItem(props)
      expect(element).toBeDefined()
    }).not.toThrow()
  })

  it('should handle edge cases gracefully', async () => {
    const { NoteItem } = await import('./note-item')

    const edgeCaseNote = {
      id: '',
      names: [''],
      description: '',
      text: '',
      file: null,
      buttons: [],
      parse_mode: 'html' as const,
      preview: null,
      created_date: '',
      edited_date: null,
      ai_description: false,
      note_group: null,
    }

    const props = {
      note: edgeCaseNote,
      selectedChatId: null,
      activeNoteId: '',
      isFirstItem: true,
      isLastItem: true,
      isSingleItem: true,
      onStartEdit: vi.fn(),
      isSidebar: false,
    }

    expect(() => {
      const element = NoteItem(props)
      expect(element).toBeDefined()
    }).not.toThrow()
  })
})
