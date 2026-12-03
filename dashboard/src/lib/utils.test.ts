import { describe, expect, it } from 'vitest'
import { cn } from './utils'

describe('cn', () => {
  it('should merge class names correctly', () => {
    expect(cn('bg-red-500', 'text-white')).toBe('bg-red-500 text-white')
  })

  it('should handle conditional classes', () => {
    expect(cn('base-class', 'conditional-class')).toBe(
      'base-class conditional-class',
    )
  })

  it('should handle undefined and null values', () => {
    expect(cn('base-class', undefined, null, 'additional')).toBe(
      'base-class additional',
    )
  })

  it('should handle empty strings', () => {
    expect(cn('base-class', '', 'additional')).toBe('base-class additional')
  })

  it('should merge conflicting Tailwind classes correctly', () => {
    expect(cn('bg-red-500 bg-blue-500')).toBe('bg-blue-500')
  })

  it('should handle arrays of classes', () => {
    expect(cn(['class1', 'class2'], 'class3')).toBe('class1 class2 class3')
  })

  it('should handle objects with boolean values', () => {
    expect(
      cn({
        'bg-red-500': true,
        'text-white': true,
        hidden: false,
      }),
    ).toBe('bg-red-500 text-white')
  })

  it('should handle complex combinations', () => {
    expect(
      cn(
        'base-class',
        {
          'bg-red-500': true,
          'bg-blue-500': false,
        },
        ['text-white', 'font-bold'],
        'p-4',
      ),
    ).toBe('base-class bg-red-500 text-white font-bold p-4')
  })

  it('should handle no arguments', () => {
    expect(cn()).toBe('')
  })

  it('should handle empty array', () => {
    expect(cn([])).toBe('')
  })

  it('should handle empty object', () => {
    expect(cn({})).toBe('')
  })

  it('should handle nested arrays and objects', () => {
    expect(
      cn('base', ['nested1', 'nested2'], { obj1: true, obj2: false }),
    ).toBe('base nested1 nested2 obj1')
  })

  it('should properly override Tailwind utilities in correct order', () => {
    expect(cn('text-sm text-lg')).toBe('text-lg')
    expect(cn('p-2 p-4 p-6')).toBe('p-6')
    expect(cn('m-1 mx-2')).toBe('m-1 mx-2')
  })
})
