'use client'

import { Monitor, Moon, Sun } from 'lucide-react'
import type * as React from 'react'
import type { VariantProps } from 'class-variance-authority'

import type {
  Resolved,
  ThemeSelection,
  ThemeTogglerProps as ThemeTogglerPrimitiveProps,
} from '@/components/animate-ui/primitives/effects/theme-toggler'
import { useTheme } from '@/lib/theme-provider'
import { ThemeToggler as ThemeTogglerPrimitive } from '@/components/animate-ui/primitives/effects/theme-toggler'
import { buttonVariants } from '@/components/animate-ui/components/buttons/icon'
import { cn } from '@/lib/utils'

const getIcon = (
  effective: ThemeSelection,
  resolved: Resolved,
  modes: Array<ThemeSelection>,
) => {
  const theme = modes.includes('system') ? effective : resolved
  return theme === 'system' ? (
    <Monitor />
  ) : theme === 'dark' ? (
    <Moon />
  ) : (
    <Sun />
  )
}

const getNextTheme = (
  effective: ThemeSelection,
  modes: Array<ThemeSelection>,
): ThemeSelection => {
  const i = modes.indexOf(effective)
  if (i === -1) return modes[0] ?? 'system'
  return modes[(i + 1) % modes.length] ?? 'system'
}

type ThemeTogglerButtonProps = React.ComponentProps<'button'> &
  VariantProps<typeof buttonVariants> & {
    modes?: Array<ThemeSelection>
    onImmediateChange?: ThemeTogglerPrimitiveProps['onImmediateChange']
    direction?: ThemeTogglerPrimitiveProps['direction']
  }

function ThemeTogglerButton({
  variant = 'default',
  size = 'default',
  modes = ['light', 'dark', 'system'],
  direction = 'ltr',
  onImmediateChange,
  onClick,
  className,
  ...props
}: ThemeTogglerButtonProps) {
  const { theme, resolvedTheme, setTheme } = useTheme()

  return (
    <ThemeTogglerPrimitive
      theme={theme}
      resolvedTheme={resolvedTheme}
      setTheme={setTheme}
      direction={direction}
      onImmediateChange={onImmediateChange}
    >
      {({ effective, resolved, toggleTheme }) => (
        <button
          type="button"
          data-slot="theme-toggler-button"
          className={cn(buttonVariants({ variant, size, className }))}
          onClick={(e) => {
            onClick?.(e)
            toggleTheme(getNextTheme(effective, modes))
          }}
          {...props}
        >
          {getIcon(effective, resolved, modes)}
        </button>
      )}
    </ThemeTogglerPrimitive>
  )
}

export { ThemeTogglerButton, type ThemeTogglerButtonProps }
