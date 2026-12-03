import { cn } from '@/lib/utils'

interface BubbleBackgroundProps {
  bubblePath: string
  isUser?: boolean
}

export function BubbleBackground({
  bubblePath,
  isUser,
}: BubbleBackgroundProps) {
  return (
    <svg
      className={cn(
        'absolute top-0 left-0 w-full h-full overflow-visible pointer-events-none',
        isUser ? 'text-primary' : 'text-card',
      )}
    >
      <title>Chat bubble background</title>
      <path
        d={bubblePath}
        fill="currentColor"
        stroke={!isUser ? 'var(--border)' : 'none'}
        strokeWidth={!isUser ? '1' : '0'}
      />
    </svg>
  )
}
