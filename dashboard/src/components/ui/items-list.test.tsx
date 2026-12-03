// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from 'vitest'

describe('ItemsList', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('should import and render correctly', async () => {
    const { ItemsList } = await import('./items-list')

    interface TestItem {
      id: string
      name: string
    }

    const mockItems: Array<TestItem> = [
      { id: '1', name: 'Item 1' },
      { id: '2', name: 'Item 2' },
    ]

    expect(() => {
      const element = ItemsList({
        items: mockItems,
        getItemId: (item: TestItem) => item.id,
        renderItem: ({ item }: { item: TestItem }) => <div>{item.name}</div>,
      })
      expect(element).toBeDefined()
    }).not.toThrow()
  })

  it('should handle empty items array', async () => {
    const { ItemsList } = await import('./items-list')

    expect(() => {
      const element = ItemsList({
        items: [],
        getItemId: (item: any) => item.id,
        renderItem: ({ item }: { item: any }) => <div>{item.name}</div>,
      })
      expect(element).toBeDefined()
    }).not.toThrow()
  })

  it('should handle single item', async () => {
    const { ItemsList } = await import('./items-list')

    interface TestItem {
      id: string
      name: string
    }

    const singleItem: Array<TestItem> = [{ id: '1', name: 'Single Item' }]

    expect(() => {
      const element = ItemsList({
        items: singleItem,
        getItemId: (item: TestItem) => item.id,
        renderItem: ({ item }: { item: TestItem }) => <div>{item.name}</div>,
      })
      expect(element).toBeDefined()
    }).not.toThrow()
  })
})
