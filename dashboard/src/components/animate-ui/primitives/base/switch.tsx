'use client'

import * as React from 'react'
import { Switch as SwitchPrimitives } from '@base-ui/react/switch'
import { m } from 'motion/react'
import type {
  HTMLMotionProps,
  LegacyAnimationControls,
  TargetAndTransition,
  VariantLabels,
} from 'motion/react'

import { getStrictContext } from '@/lib/get-strict-context'
import { useControlledState } from '@/hooks/use-controlled-state'

type SwitchContextType = {
  isChecked: boolean
  setIsChecked: SwitchProps['onCheckedChange']
  isPressed: boolean
  setIsPressed: (isPressed: boolean) => void
}

const [SwitchProvider, useSwitch] =
  getStrictContext<SwitchContextType>('SwitchContext')

type SwitchProps = Omit<
  React.ComponentProps<typeof SwitchPrimitives.Root>,
  'render'
> &
  HTMLMotionProps<'button'>

function Switch({
  name,
  defaultChecked,
  checked,
  onCheckedChange,
  nativeButton,
  disabled,
  readOnly,
  required,
  inputRef,
  id,
  ...props
}: SwitchProps) {
  const [isPressed, setIsPressed] = React.useState(false)
  const [isChecked, setIsChecked] = useControlledState({
    value: checked,
    defaultValue: defaultChecked,
    onChange: onCheckedChange,
  })

  return (
    <SwitchProvider
      value={{ isChecked, setIsChecked, isPressed, setIsPressed }}
    >
      <SwitchPrimitives.Root
        name={name}
        defaultChecked={defaultChecked}
        checked={checked}
        onCheckedChange={setIsChecked}
        nativeButton={nativeButton}
        disabled={disabled}
        readOnly={readOnly}
        required={required}
        inputRef={inputRef}
        id={id}
        render={
          <m.button
            data-slot="switch"
            whileTap="tap"
            initial={false}
            onTapStart={() => setIsPressed(true)}
            onTapCancel={() => setIsPressed(false)}
            onTap={() => setIsPressed(false)}
            {...props}
          />
        }
      />
    </SwitchProvider>
  )
}

type SwitchThumbProps = Omit<
  React.ComponentProps<typeof SwitchPrimitives.Thumb>,
  'render'
> &
  HTMLMotionProps<'div'> & {
    pressedAnimation?:
      | TargetAndTransition
      | VariantLabels
      | boolean
      | LegacyAnimationControls
  }

function SwitchThumb({
  pressedAnimation,
  transition = { type: 'spring', stiffness: 300, damping: 25 },
  ...props
}: SwitchThumbProps) {
  const { isPressed } = useSwitch()

  return (
    <SwitchPrimitives.Thumb
      render={
        <m.div
          data-slot="switch-thumb"
          whileTap="tab"
          layout
          transition={transition}
          animate={isPressed ? pressedAnimation : undefined}
          {...props}
        />
      }
    />
  )
}

type SwitchIconPosition = 'left' | 'right' | 'thumb'

type SwitchIconProps = HTMLMotionProps<'div'> & {
  position: SwitchIconPosition
}

function SwitchIcon({
  position,
  transition = { type: 'spring', bounce: 0 },
  ...props
}: SwitchIconProps) {
  const { isChecked } = useSwitch()

  const isAnimated = React.useMemo(() => {
    if (position === 'right') return !isChecked
    if (position === 'left') return isChecked
    return true // position === 'thumb'
  }, [position, isChecked])

  return (
    <m.div
      data-slot={`switch-${position}-icon`}
      animate={
        isAnimated ? { scale: 1, opacity: 1 } : { scale: 0.95, opacity: 0 }
      }
      transition={transition}
      {...props}
    />
  )
}

export {
  Switch,
  SwitchThumb,
  SwitchIcon,
  useSwitch,
  type SwitchProps,
  type SwitchThumbProps,
  type SwitchIconProps,
  type SwitchIconPosition,
  type SwitchContextType,
}
