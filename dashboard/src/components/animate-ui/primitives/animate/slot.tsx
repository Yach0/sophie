'use client'
/* eslint react-hooks/static-components: "off" */

import * as React from 'react'
import { isMotionComponent, m } from 'motion/react'
import type { HTMLMotionProps } from 'motion/react'
import { cn } from '@/lib/utils'

type AnyProps = Record<string, unknown>

type DOMMotionProps<T extends HTMLElement = HTMLElement> = Omit<
  HTMLMotionProps<keyof HTMLElementTagNameMap>,
  'ref'
> & { ref?: React.Ref<T> }

type WithAsChild<TBase extends object> =
  | (TBase & { asChild: true; children: React.ReactElement })
  | (TBase & { asChild?: false | undefined })

type SlotProps<T extends HTMLElement = HTMLElement> = {
  children?: any
} & DOMMotionProps<T>

const motionComponentCache = new Map<
  React.ElementType,
  React.ComponentType<AnyProps>
>()

function mergeRefs<T>(
  ...refs: Array<React.Ref<T> | undefined>
): React.RefCallback<T> {
  return (node) => {
    refs.forEach((ref) => {
      if (!ref) return
      if (typeof ref === 'function') {
        ref(node)
      } else {
        ref.current = node
      }
    })
  }
}

function mergeProps<T extends HTMLElement>(
  childProps: AnyProps,
  slotProps: DOMMotionProps<T>,
): AnyProps {
  const merged: AnyProps = { ...childProps, ...slotProps }

  if (childProps.className || slotProps.className) {
    merged.className = cn(childProps.className as string, slotProps.className)
  }

  if (childProps.style || slotProps.style) {
    merged.style = {
      ...(childProps.style as React.CSSProperties),
      ...(slotProps.style as React.CSSProperties),
    }
  }

  return merged
}

function getMotionComponent(type: React.ElementType) {
  const cached = motionComponentCache.get(type)
  if (cached) {
    return cached
  }

  const component = m.create(type)
  motionComponentCache.set(type, component)
  return component
}

function Slot<T extends HTMLElement = HTMLElement>({
  children,
  ref,
  ...props
}: SlotProps<T>) {
  if (!React.isValidElement(children)) return null

  const isAlreadyMotion =
    typeof children.type === 'object' && isMotionComponent(children.type)

  const Base = isAlreadyMotion
    ? (children.type as React.ElementType)
    : getMotionComponent(children.type as React.ElementType)

  const { ref: childRef, ...childProps } = children.props as AnyProps

  const mergedProps = mergeProps(childProps, props)

  return React.createElement(Base, {
    ...mergedProps,
    ref: mergeRefs(childRef as React.Ref<T>, ref),
  })
}

export {
  Slot,
  type SlotProps,
  type WithAsChild,
  type DOMMotionProps,
  type AnyProps,
}
