import * as React from 'react'

interface CommonControlledStateProps<T> {
  value?: T
  defaultValue?: T
}

export function useControlledState<T, TRest extends Array<any> = []>(
  props: CommonControlledStateProps<T> & {
    onChange?: (value: T, ...args: TRest) => void
  },
): readonly [T, (next: T, ...args: TRest) => void] {
  const { value, defaultValue, onChange } = props

  const [internalState, setInternalState] = React.useState<T>(
    value !== undefined ? value : (defaultValue as T),
  )
  const state = value !== undefined ? value : internalState

  const setState = React.useCallback(
    (next: T, ...args: TRest) => {
      if (value === undefined) setInternalState(next)
      onChange?.(next, ...args)
    },
    [onChange, value],
  )

  return [state, setState] as const
}
