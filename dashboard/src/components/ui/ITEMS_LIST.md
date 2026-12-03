# ItemsList Component

A generic, reusable list component that handles rounded corners and item grouping for any type of data items.

## Features

- **Automatic rounded corners**: Handles single item, first item, last item, and middle item styling
- **Accessibility**: Uses semantic HTML button elements with proper ARIA attributes
- **TypeScript support**: Fully typed with generics
- **Flexible rendering**: Custom render function for each item
- **Empty states**: Support for custom empty state components
- **Active states**: Built-in support for highlighting active items

## Usage

```tsx
import { ItemsList } from '@/components/ui/items-list'

interface MyItem {
  id: string
  name: string
  description?: string
}

function MyComponent() {
  const items: MyItem[] = [
    { id: '1', name: 'Item 1', description: 'Description 1' },
    { id: '2', name: 'Item 2', description: 'Description 2' },
  ]

  return (
    <ItemsList<MyItem>
      items={items}
      getItemId={(item) => item.id}
      onItemClick={(item) => console.log('Clicked:', item)}
      activeItemId="2"
      renderItem={({ item, isActive }) => (
        <div>
          <h3 className={isActive ? 'text-primary' : ''}>{item.name}</h3>
          {item.description && (
            <p className="text-sm text-muted-foreground">{item.description}</p>
          )}
        </div>
      )}
      emptyState={<div>No items found</div>}
    />
  )
}
```

## Props

### `ItemsListProps<T>`

| Property       | Type                                               | Description                         |
| -------------- | -------------------------------------------------- | ----------------------------------- |
| `items`        | `Array<T> \| undefined`                            | Array of items to render            |
| `activeItemId` | `string \| undefined`                              | ID of the currently active item     |
| `getItemId`    | `(item: T) => string`                              | Function to get unique ID from item |
| `onItemClick`  | `(item: T) => void`                                | Click handler for items             |
| `renderItem`   | `(props: ItemListItemProps<T>) => React.ReactNode` | Render function for each item       |
| `emptyState`   | `React.ReactNode`                                  | Component to show when no items     |
| `loadingState` | `React.ReactNode`                                  | Component to show while loading     |
| `className`    | `string`                                           | Additional CSS classes              |

### `ItemListItemProps<T>`

| Property       | Type                | Description                    |
| -------------- | ------------------- | ------------------------------ |
| `item`         | `T`                 | The current item               |
| `index`        | `number`            | Item index in the array        |
| `isFirstItem`  | `boolean`           | Whether this is the first item |
| `isLastItem`   | `boolean`           | Whether this is the last item  |
| `isSingleItem` | `boolean`           | Whether this is the only item  |
| `isActive`     | `boolean`           | Whether this item is active    |
| `onItemClick`  | `(item: T) => void` | Click handler                  |
| `children`     | `React.ReactNode`   | Rendered content               |

## Styling

The component automatically applies rounded corners based on item position:

- **Single item**: `rounded-2xl`
- **First item**: `rounded-t-2xl rounded-b-sm`
- **Last item**: `rounded-b-2xl rounded-t-sm`
- **Middle items**: `rounded-sm`

Active items get `bg-primary/10 text-primary lg:border-primary` styling, while inactive items get `bg-secondary/30 hover:bg-accent active:bg-accent/50 border-border`.

## Examples

### Notes List (Current Implementation)

The existing NotesList component has been refactored to use ItemsList:

```tsx
// src/components/notes/notes-list-container.tsx
const renderNoteItem = (props: ItemListItemProps<NoteResponse>) => {
  const { item: note, isActive } = props

  return (
    <NoteItemContent
      note={note}
      isActive={!!isActive}
      isLoading={false}
      isSidebar={isSidebar}
    />
  )
}

;<ItemsList<NoteResponse>
  items={notes}
  activeItemId={activeNoteId}
  getItemId={(note) => note.id}
  onItemClick={onStartEdit}
  renderItem={renderNoteItem}
  emptyState={
    <NotesListEmptyStates notes={notes} selectedChatId={selectedChatId} />
  }
/>
```

### Custom List with Different Styling

You can override the default styling by providing custom classes:

```tsx
<ItemsList<MyItem>
  items={items}
  getItemId={(item) => item.id}
  renderItem={({ item }) => <div>{item.name}</div>}
  className="gap-2" // Custom gap between items
/>
```

## Migration from NotesList

If you have a component similar to the original NotesList, you can migrate it by:

1. Define your item type (if not already)
2. Create a render function that uses your existing item component
3. Replace the manual mapping with ItemsList
4. Remove the manual rounded corner logic from your item component

The rounded corner logic is now handled automatically by ItemsList, so your item components should focus only on rendering the content.
