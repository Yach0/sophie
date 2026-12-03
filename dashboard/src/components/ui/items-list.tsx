/**
 * Generic Items List Component
 * A reusable list component that handles rounded corners and item grouping
 */

import { cn } from '@/lib/utils'

export interface ItemListItemProps<T> {
  item: T
  index: number
  isFirstItem: boolean
  isLastItem: boolean
  isSingleItem: boolean
  isActive?: boolean
  onItemClick?: (item: T) => void
  children: React.ReactNode
}

function ItemListItem<T>({
  isFirstItem,
  isLastItem,
  isSingleItem,
  isActive = false,
  onItemClick,
  children,
  item,
}: ItemListItemProps<T>) {
  return (
    <button
      type="button"
      onClick={() => onItemClick?.(item)}
      className={cn(
        'w-full cursor-pointer p-4 transition-colors lg:border text-left',
        isActive
          ? 'bg-primary/10 text-primary lg:border-primary'
          : 'bg-secondary/30 hover:bg-accent active:bg-accent/50 border-border',
        isSingleItem
          ? 'rounded-2xl'
          : isFirstItem
            ? 'rounded-t-2xl rounded-b-sm'
            : isLastItem
              ? 'rounded-b-2xl rounded-t-sm'
              : 'rounded-sm',
      )}
    >
      {children}
    </button>
  )
}

export interface ItemsListProps<T> {
  items: Array<T> | undefined
  activeItemId?: string
  getItemId: (item: T) => string
  onItemClick?: (item: T) => void
  renderItem: (props: ItemListItemProps<T>) => React.ReactNode
  emptyState?: React.ReactNode
  loadingState?: React.ReactNode
  className?: string
}

interface ItemsListRowProps<T> extends ItemListItemProps<T> {
  renderItem: (props: ItemListItemProps<T>) => React.ReactNode
}

function ItemsListRow<T>({ renderItem, ...props }: ItemsListRowProps<T>) {
  const RenderItem = renderItem as React.ComponentType<ItemListItemProps<T>>

  return (
    <ItemListItem<T> {...props}>
      <RenderItem {...props} />
    </ItemListItem>
  )
}

export function ItemsList<T>({
  items,
  activeItemId,
  getItemId,
  onItemClick,
  renderItem,
  emptyState,
  loadingState,
  className,
}: ItemsListProps<T>) {
  if (loadingState && !items) {
    return <>{loadingState}</>
  }

  if (!items?.length) {
    return <>{emptyState}</>
  }

  return (
    <div className={cn('flex flex-col gap-1', className)}>
      {items.map((item, index) => (
        <ItemsListRow<T>
          key={getItemId(item)}
          item={item}
          index={index}
          isFirstItem={index === 0}
          isLastItem={index === items.length - 1}
          isSingleItem={items.length === 1}
          isActive={activeItemId === getItemId(item)}
          onItemClick={onItemClick}
          renderItem={renderItem}
        >
          {null}
        </ItemsListRow>
      ))}
    </div>
  )
}
