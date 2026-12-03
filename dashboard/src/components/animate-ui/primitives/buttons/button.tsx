'use client'

import { m } from 'motion/react'
import type { HTMLMotionProps } from 'motion/react'

import type { WithAsChild } from '@/components/animate-ui/primitives/animate/slot'
import { Slot } from '@/components/animate-ui/primitives/animate/slot'

type ButtonProps = WithAsChild<
  HTMLMotionProps<'button'> & {
    hoverScale?: number
    tapScale?: number
  }
>

function Button({
  hoverScale = 1.0,
  tapScale = 0.95,
  asChild = false,
  ...props
}: ButtonProps) {
  const Component = asChild ? Slot : m.button

  return (
    <Component
      whileTap={{ scale: tapScale }}
      whileHover={{ scale: hoverScale }}
      {...props}
    />
  )
}

export { Button, type ButtonProps }
