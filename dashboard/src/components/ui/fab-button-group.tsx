import { m } from 'motion/react'
import type * as React from 'react'
import { cn } from '@/lib/utils'
import { ButtonGroup } from '@/components/ui/button-group'

const MotionButtonGroup = m.create(ButtonGroup)

interface FabButtonGroupProps extends React.ComponentProps<
  typeof MotionButtonGroup
> {}

function FabButtonGroup({
  className,
  children,
  ...props
}: FabButtonGroupProps) {
  return (
    <MotionButtonGroup
      layoutId="fab-group"
      className={cn(
        'h-14 fixed right-6 bottom-[calc(var(--safe-bottom)+1.5rem)] z-50 flex items-center bg-black/25 backdrop-blur-md rounded-full shadow-md border border-white/10 overflow-hidden',
        className,
      )}
      {...props}
    >
      {children}
    </MotionButtonGroup>
  )
}

export { FabButtonGroup }
